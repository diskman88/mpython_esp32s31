# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""MAX30102 光学采样 · 接线实验。采集红光和红外原始数据，不作医疗判断。"""

from max30102 import MAX30102


def run(bus):
    sensor = MAX30102(bus)
    try:
        sensor.setup()
        return sensor.read_sequential(5)
    finally:
        sensor.shutdown()
