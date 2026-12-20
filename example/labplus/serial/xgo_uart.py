# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

from machine import UART, Pin
from xgo import XGO

uart = UART(1, baudrate=115200, tx=Pin(42), rx=Pin(43), timeout=500, timeout_char=50)
try:
    dev = XGO(uart)
    print("battery", dev.read_battery())
finally:
    uart.deinit()
