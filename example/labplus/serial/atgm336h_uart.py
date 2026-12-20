# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

from machine import UART, Pin
from ATGM336H_5N import GPS

uart = UART(1, baudrate=9600, tx=Pin(42), rx=Pin(43), timeout=500, timeout_char=50)
try:
    dev = GPS(uart)
    for _ in range(100):
        dev.GNSS_Read()
        if dev.GNSS_Parese():
            print("fix UTC", dev.UTC_Time)
            break
    else:
        print("No valid RMC fix")
finally:
    uart.deinit()
