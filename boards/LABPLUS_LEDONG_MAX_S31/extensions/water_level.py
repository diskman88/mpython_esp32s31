# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import mpython
from _lp_water_level import WaterLevelSensor as _Driver


class WaterLevelSensor(_Driver):
    def __init__(self, pin):
        super().__init__(mpython.MPythonPin(pin, mpython.PinMode.ANALOG))
