# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""DelveBit 力传感器 · 接线实验。传入已核实地址的共享 I²C 总线。不要释放公共总线。旧款力传感器按拨码选择地址，0x6F 是示例，单位 N。"""

from delvebit import DelveBit


def run(bus, address):
    return DelveBit(address, bus).common_measure()
