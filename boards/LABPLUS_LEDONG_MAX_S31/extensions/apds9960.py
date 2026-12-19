# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import mpython
from _lp_apds9960 import Gesture as _Driver


class Gesture(_Driver):
    def __init__(self, i2c=mpython.i2c, address=0x39):
        super().__init__(i2c, address=address)
