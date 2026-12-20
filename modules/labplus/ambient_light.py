# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import time


class AmbientLight:
    def __init__(self, i2c):
        self.i2c = i2c

    def getLight(self):
        self.i2c.writeto(0x23, b"\x10")
        time.sleep_ms(180)
        high, low = self.i2c.readfrom(0x23, 2)
        return int((high << 8 | low) / 1.2)
