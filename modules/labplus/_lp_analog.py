# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

class _Analog:
    active_high = True

    def __init__(self, pin):
        from machine import ADC, Pin
        from mpython import _gpio
        self._adc = ADC(Pin(_gpio(pin)))

    def get_raw_val(self):
        # Keep the sensor thresholds in their original 12-bit units.
        return (self._adc.read_u16() * 4095 + 32767) // 65535

    def deinit(self):
        if hasattr(self._adc, "deinit"):
            self._adc.deinit()

    def set_threshold(self, threshold):
        if not 0 <= threshold <= 4095:
            raise ValueError("expected 0-4095")
        self.threshold = threshold

    def detect(self):
        value = self.get_raw_val()
        return value >= self.threshold if self.active_high else value <= self.threshold
