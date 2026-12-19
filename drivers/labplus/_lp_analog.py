# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

class _Analog:
    active_high = True

    def __init__(self, pin):
        """Accept a 0..4095 read_analog() input provided by the board."""
        self.pin = pin

    def get_raw_val(self):
        return self.pin.read_analog()

    def set_threshold(self, threshold):
        if not 0 <= threshold <= 4095:
            raise ValueError("expected 0-4095")
        self.threshold = threshold

    def detect(self):
        value = self.get_raw_val()
        return value >= self.threshold if self.active_high else value <= self.threshold
