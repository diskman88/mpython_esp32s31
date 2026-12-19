# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import mpython
from _lp_delvebit import DelveBit as _Driver


class DelveBit(_Driver):
    def __init__(self, address, i2c=mpython.i2c):
        super().__init__(address, i2c)
