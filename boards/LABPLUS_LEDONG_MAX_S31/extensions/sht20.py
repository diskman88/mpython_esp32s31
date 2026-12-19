# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import mpython
from _lp_sht20 import SHT20 as _Driver


class SHT20(_Driver):
    def __init__(self, i2c=mpython.i2c):
        super().__init__(i2c)
