# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Analog dust sensor. Calibrate the ADC input divider and clean-air baseline."""
import time
from mpython import _gpio
from mpython import MPythonPin, PinMode


class PM25:
    def __init__(self, analog=42, led=43, divider=1, baseline=0.6):
        analog = _gpio(analog)
        led = _gpio(led)
        if analog == led or divider <= 0:
            raise ValueError("invalid dust sensor configuration")
        self._adc = MPythonPin(analog, PinMode.ANALOG)
        self._led = MPythonPin(led, PinMode.OUT)
        self._led.write_digital(0)
        self._divider = divider
        self.VOC = baseline

    def calc_density(self, vo, k=0.5):
        return max(0, vo - self.VOC) * 100 / k

    def read(self):
        self._led.write_digital(1)
        try:
            time.sleep_us(280)
            mv = self._adc.read_analog_mv()
            time.sleep_us(40)
        finally:
            self._led.write_digital(0)
            time.sleep_us(9680)
        return self.calc_density(mv * self._divider / 1000)

    def dustDensity_average(self, times=3):
        if times <= 0:
            raise ValueError("positive sample count required")
        return sum(self.read() for _ in range(times)) / times
