# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""DelveBit 电导率 · 接线实验。传入已核实地址的共享 I²C 总线。不要释放公共总线。地址按实物拨码核实。仅返回两字节原始数据，不假设量程、符号或比例。"""

from delvebit import DelveBit


def run(bus, address):
    return DelveBit(address, bus).read_raw()
