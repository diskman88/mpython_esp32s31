# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""Bluebit 超声波测距 · 接线实验。传入已核实地址的共享 I²C 总线。不要释放公共总线。"""

from ultrasonic import Ultrasonic


def run(bus):
    return Ultrasonic(bus).distance()
