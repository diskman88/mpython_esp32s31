# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""外接 SPL06 气压 · 接线实验。传入已核实地址的共享 I²C 总线。不要释放公共总线。使用地址 0x77，复用总线。read() 依次返回温度（℃）和气压（Pa）。"""

from spl06 import SPL06


def run(bus):
    sensor = SPL06(bus, 0x77)
    try:
        return sensor.read()
    finally:
        sensor.deinit()
