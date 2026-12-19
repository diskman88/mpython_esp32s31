# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Reusable IO operations on native GPIOs. Importing this module opens no pins."""
from mpython import MPythonPin, PinMode
from mpython import _gpio


class _Channel:
    def deinit(self):
        self._pin.deinit()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.deinit()


class AnalogInput(_Channel):
    def __init__(self, pin):
        self._pin = MPythonPin(_gpio(pin), PinMode.ANALOG)

    def read(self):
        return self._pin.read_analog()

    def percent(self, low=0, high=4095):
        if high <= low:
            raise ValueError("expected high > low")
        return max(0, min(100, (self.read() - low) * 100 / (high - low)))

    def detect(self, threshold, active_high=True):
        if not 0 <= threshold <= 4095:
            raise ValueError("expected threshold 0..4095")
        value = self.read()
        return value >= threshold if active_high else value <= threshold


class DualAnalogInput:
    def __init__(self, first, second):
        first, second = _gpio(first), _gpio(second)
        if first == second:
            raise ValueError("need two distinct ADC pins")
        self.first = AnalogInput(first)
        try:
            self.second = AnalogInput(second)
        except BaseException:
            self.first.deinit()
            raise

    def read(self):
        return self.first.read(), self.second.read()

    def deinit(self):
        try:
            self.first.deinit()
        finally:
            self.second.deinit()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.deinit()


class DigitalInput(_Channel):
    def __init__(self, pin, *, pull=None):
        self._pin = MPythonPin(_gpio(pin), PinMode.IN, pull)

    def read(self):
        return self._pin.read_digital()

    def active(self, active_level, debounce_ms=0):
        if active_level not in (0, 1) or type(debounce_ms) is not int or debounce_ms < 0:
            raise ValueError("invalid level or debounce interval")
        if self.read() != active_level:
            return False
        if debounce_ms:
            import time
            time.sleep_ms(debounce_ms)
            return self.read() == active_level
        return True


class DigitalOutput(_Channel):
    def __init__(self, pin, *, active_level):
        if active_level not in (0, 1):
            raise ValueError("expected active_level 0 or 1")
        self._level = int(active_level)
        self._pin = MPythonPin(_gpio(pin), PinMode.OUT,
                               initial=1 - self._level)

    def on(self):
        self._pin.write_digital(self._level)

    def off(self):
        self._pin.write_digital(1 - self._level)

    def deinit(self):
        if not self._pin._closed:
            try:
                self.off()
            finally:
                super().deinit()


class PWMOutput(_Channel):
    """Active-high PWM only. Duty 0..1023, frequency in Hz."""
    def __init__(self, pin, *, freq):
        if type(freq) is not int or freq <= 0:
            raise ValueError("expected positive frequency")
        self._freq = freq
        self._pin = MPythonPin(_gpio(pin), PinMode.PWM)
        try:
            self.write(0)
        except BaseException:
            self._pin.deinit()
            raise

    def write(self, duty):
        if type(duty) is not int or not 0 <= duty <= 1023:
            raise ValueError("expected duty 0..1023")
        self._pin.write_analog(duty, self._freq)

    def deinit(self):
        if not self._pin._closed:
            try:
                self.write(0)
            finally:
                super().deinit()
