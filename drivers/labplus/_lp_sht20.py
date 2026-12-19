# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

from _lp_i2c import _Sensor


class SHT20(_Sensor):
    def temperature(self):
        return (self._sample(0x40, 0xf3, 100) & 0xfffc) * 175.72 / 65536 - 46.85

    def humidity(self):
        return (self._sample(0x40, 0xf5, 40) & 0xfffc) * 125 / 65536 - 6
