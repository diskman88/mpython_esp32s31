# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""串口气象站 · 接线实验。主控 TX 接模块 RX，主控 RX 接模块 TX。485 转串口模块接主控 UART，风速风向探头接转换模块的 485 侧，采用 4800。禁止把 A/B 直接连到 GPIO。"""

from machine import Pin, UART
from weather import WEATHER


def run(tx, rx, port=1, baud=4800):
    uart = UART(port, baud, tx=Pin(tx), rx=Pin(rx), stop=1, timeout=200, timeout_char=20)
    try:
        station = WEATHER(uart)
        return station.read_wind_power(), station.read_wind_direction()
    finally:
        uart.deinit()
