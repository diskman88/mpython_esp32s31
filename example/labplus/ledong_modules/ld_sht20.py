# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""SHT20 温湿度 · 接线实验。传入已核实地址的共享 I²C 总线。不要释放公共总线。"""

from sht20 import SHT20


def run(bus):
    sensor = SHT20(bus)
    return sensor.temperature(), sensor.humidity()
