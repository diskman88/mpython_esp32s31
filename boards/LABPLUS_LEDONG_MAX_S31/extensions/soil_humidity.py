# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import mpython
from _lp_soil_humidity import SoilHumiditySensor as _Driver


class SoilHumiditySensor(_Driver):
    def __init__(self, pin):
        super().__init__(mpython.MPythonPin(pin, mpython.PinMode.ANALOG))
