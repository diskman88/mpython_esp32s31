# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import mpython
from _lp_forece import Forece as _Driver


class Forece(_Driver):
    def __init__(self, i2c=mpython.i2c):
        super().__init__(i2c)
