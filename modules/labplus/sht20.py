# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import time


class SHT20:
    def __init__(self, i2c):
        self.i2c = i2c

    def _sample(self, command, delay):
        self.i2c.writeto(0x40, command)
        time.sleep_ms(delay)
        high, low = self.i2c.readfrom(0x40, 2)
        return (high << 8 | low) & 0xfffc

    def temperature(self):
        return self._sample(b"\xf3", 100) * 175.72 / 65536 - 46.85

    def humidity(self):
        return self._sample(b"\xf5", 40) * 125 / 65536 - 6
