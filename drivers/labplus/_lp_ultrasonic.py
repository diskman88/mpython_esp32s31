# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import time
from _lp_i2c import _Sensor


class Ultrasonic(_Sensor):
    def distance(self):
        self.i2c.writeto(0x0b, b"\x01")
        time.sleep_ms(2)
        lo, hi = self.i2c.readfrom(0x0b, 2)
        return min(200, (lo + 256 * hi) / 10)
