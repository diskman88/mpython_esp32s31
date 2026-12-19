# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import mpython
from _lp_gas import GasSensor as _Driver


class GasSensor(_Driver):
    def __init__(self, pin):
        super().__init__(mpython.MPythonPin(pin, mpython.PinMode.ANALOG))
