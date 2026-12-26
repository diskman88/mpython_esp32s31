# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""四位数码管 HT16K33 · 接线实验。传入已核实地址的共享 I²C 总线。不要释放公共总线。仅适用于地址 0x70 的乐动 HT16K33 版本。确认芯片后显示 0–9999。"""

from ledong_digits import Digits


def run(bus):
    Digits(bus, "HT16K33").show(1234)
