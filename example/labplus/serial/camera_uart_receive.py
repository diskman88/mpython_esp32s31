# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

from machine import UART, Pin
import time
from camera_uart import CameraUART

uart = UART(1, baudrate=115200, tx=Pin(42), rx=Pin(43), timeout=500, timeout_char=50)
try:
    dev = CameraUART(uart, "K210")
    for _ in range(200):
        packet = dev.receive()
        if packet is not None:
            print(packet)
            break
        time.sleep_ms(50)
    else:
        print("No complete frame")
finally:
    uart.deinit()
