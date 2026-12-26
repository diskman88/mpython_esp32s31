# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""ATGM336H 定位 · 接线实验。主控 TX 接模块 RX，主控 RX 接模块 TX。"""

from machine import Pin, UART
from ATGM336H_5N import GPS


def run(tx, rx, port=1, baud=9600):
    uart = UART(port, baud, tx=Pin(tx), rx=Pin(rx), stop=1, timeout=200, timeout_char=20)
    try:
        gps = GPS(uart)
        for _ in range(30):
            line = gps.GNSS_Read()
            if line and gps.GNSS_Parese():
                return line
    finally:
        uart.deinit()
