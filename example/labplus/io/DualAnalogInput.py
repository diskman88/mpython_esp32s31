# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

from labplus_io import DualAnalogInput


def sample(first, second):
    with DualAnalogInput(first, second) as sensor:
        return sensor.read()


# 按已核实的左右或 X/Y 顺序传参，例如 print(sample(42, 43))
