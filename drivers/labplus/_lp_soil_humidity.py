# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

from _lp_analog import _Analog


class SoilHumiditySensor(_Analog):
    threshold = 2500
    active_high = False
