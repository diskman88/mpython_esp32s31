# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import mpython
from _lp_max30102 import MAX30102 as _Driver


class MAX30102(_Driver):
    def __init__(self, i2c=mpython.i2c):
        super().__init__(i2c)
