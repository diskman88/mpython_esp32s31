# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Analog dust sensor. Calibrate the ADC input divider and clean-air baseline."""
import time
from machine import ADC, Pin


class PM25:
    def __init__(self, analog, led, divider=1, baseline=0.6):
        from mpython import _gpio
        analog = _gpio(analog)
        led = _gpio(led)
        if analog == led or divider <= 0:
            raise ValueError("invalid dust sensor configuration")
        self._led = Pin(led, Pin.OUT, value=0)
        self._adc = ADC(Pin(analog))
        self._divider = divider
        self.VOC = baseline

    def deinit(self):
        self._led.value(0)
        if hasattr(self._adc, "deinit"):
            self._adc.deinit()

    def calc_density(self, vo, k=0.5):
        return max(0, vo - self.VOC) * 100 / k

    def read(self):
        self._led.value(1)
        try:
            time.sleep_us(280)
            uv = self._adc.read_uv()
            time.sleep_us(40)
        finally:
            self._led.value(0)
            time.sleep_us(9680)
        return self.calc_density(uv * self._divider / 1000000)

    def dustDensity_average(self, times=3):
        if times <= 0:
            raise ValueError("positive sample count required")
        return sum(self.read() for _ in range(times)) / times
