# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""ASRPRO 离线语音识别 · 接线实验。主控 TX 接模块 RX，主控 RX 接模块 TX。外接串口识别模块返回十进制指令编号，需配合词条表。默认 115200，实物配置为 9600 时同步修改。"""

from machine import Pin, UART
from asrpro import ASRPRO
import time


def run(tx, rx, port=1, baud=115200):
    uart = UART(port, baud, tx=Pin(tx), rx=Pin(rx), stop=1, timeout=200, timeout_char=20)
    try:
        sensor = ASRPRO(uart)
        for _ in range(250):
            result = sensor.read()
            if result is not None:
                return result
            time.sleep_ms(20)
    finally:
        uart.deinit()
