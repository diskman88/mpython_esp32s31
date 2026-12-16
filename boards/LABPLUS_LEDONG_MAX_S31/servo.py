# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Servo output on Ledong Max S31 connector pins."""
from mpython import MPythonPin, PinMode


class Servo:
    def __init__(self, pin, freq=50, angle=0, min_us=750, max_us=2250, actuation_range=180):
        if not 0 < min_us < max_us or not actuation_range > 0:
            raise ValueError("invalid servo range")
        self.min_us = min_us
        self.max_us = max_us
        self.actuation_range = actuation_range
        self.angle = angle
        self._pin = MPythonPin(pin, PinMode.PWM)
        self.pin_id = self._pin.id
        self.pwm = self._pin.pwm
        try:
            self.freq(freq)
        except Exception:
            self.deinit()
            raise

    def freq(self, freq=50):
        if not isinstance(freq, int) or freq <= 0 or freq * self.max_us >= 1000000:
            raise ValueError("invalid servo frequency")
        if self.pwm is None:
            raise ValueError("servo is deinitialized")
        self.pwm.freq(freq)

    def write_angle(self, angle):
        if self.pwm is None:
            raise ValueError("servo is deinitialized")
        angle = min(self.actuation_range, max(0, angle))
        pulse = self.min_us + (self.max_us - self.min_us) * angle / self.actuation_range
        self.pwm.duty_ns(round(pulse * 1000))
        self.angle = angle

    def deinit(self):
        self._pin.deinit()
        self.pwm = None
