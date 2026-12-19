# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import time


class _Sensor:
    def __init__(self, i2c):
        self.i2c = i2c

    def _sample(self, address, command, delay):
        self.i2c.writeto(address, bytes([command]))
        time.sleep_ms(delay)
        first, second = self.i2c.readfrom(address, 2)
        return first * 256 + second
