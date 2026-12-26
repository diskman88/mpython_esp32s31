# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""MFRC522 外接读卡器（硬件 I²C） · 接线实验。传入已核实地址的共享 I²C 总线。不要释放公共总线。传入硬件 machine.I2C 和模块的 7 位地址。与板载读卡器同地址时使用另一条硬件总线。"""

from rfid import Reader


def run(bus):
    reader = Reader(bus, address=0x2f)
    try:
        return reader.uid()
    finally:
        reader.deinit()
