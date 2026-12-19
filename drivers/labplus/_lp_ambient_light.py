# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

from _lp_i2c import _Sensor


class AmbientLight(_Sensor):
    def getLight(self):
        return int(self._sample(0x23, 0x10, 180) / 1.2)
