# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""四位数码管 TM1650 · 接线实验。传入已核实地址的共享 I²C 总线。不要释放公共总线。确认芯片。控制地址 0x24，另占用 0x34 至 0x37。 商品页未区分版本，先核对芯片，HT16K33 请查询 digits_ht16k33。"""

from ledong_digits import Digits


def run(bus):
    Digits(bus, "TM1650").show(1234)
