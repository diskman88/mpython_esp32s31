# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""DC01 新版 PM2.5 · 接线实验。主控 TX 接模块 RX，主控 RX 接模块 TX。带模块的探头用 UART 9600，等待上电稳定。无新有效帧时返回 None。"""

from machine import Pin, UART
from dc01 import DC01
import time


def run(tx, rx, port=1, baud=9600):
    uart = UART(port, baud, tx=Pin(tx), rx=Pin(rx), stop=1, timeout=200, timeout_char=20)
    try:
        sensor = DC01(uart)
        for _ in range(150):
            value = sensor.read()
            if value is not None:
                return value
            time.sleep_ms(100)
    finally:
        uart.deinit()
