# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""DelveBit 磁感应强度 · 接线实验。传入已核实地址的共享 I²C 总线。不要释放公共总线。地址按实物拨码核实。有符号大端两字节除以 100，单位 mT。"""

from delvebit import DelveBit


def run(bus, address):
    return DelveBit(address, bus).common_measure()
