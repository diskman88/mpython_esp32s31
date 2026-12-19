# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import mpython
from _lp_paj7620 import PAJ7620 as _Driver


class PAJ7620(_Driver):
    def __init__(self, i2c=mpython.i2c, *, profile=None):
        super().__init__(i2c, profile=profile)
