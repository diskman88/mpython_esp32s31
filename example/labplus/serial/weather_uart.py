# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

from machine import UART, Pin
from weather import WEATHER

uart = UART(1, baudrate=9600, tx=Pin(42), rx=Pin(43), timeout=500, timeout_char=50)
try:
    dev = WEATHER(uart)
    print("rain", dev.read_rainfall())
finally:
    uart.deinit()
