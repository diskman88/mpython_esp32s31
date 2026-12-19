# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

from labplus_io import AnalogInput


def sample(pin):
    with AnalogInput(pin) as sensor:
        return sensor.read()  # 原始读数，换算物理量需要标定


# 确认信号接到 GPIO42 后可调用 print(sample(42))
