# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import mpython
from _lp_ir_obstacle import IRObstacle as _Driver


class IRObstacle(_Driver):
    def __init__(self, pin):
        super().__init__(mpython.MPythonPin(pin, mpython.PinMode.ANALOG))
