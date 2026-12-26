# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

from machine import Pin, UART
from mpython import PIN_MAP
from k230 import K230

# Tested on Ledong V2 P0/P1. Check TX/RX polarity on other hosts and cables.
# Ledong MAX: P0/P1, P2/P3 or P4/P6. Ledong V2 also has P8/P9.
UART_ID = 1
TX_GPIO = PIN_MAP["P1"]  # to camera RX
RX_GPIO = PIN_MAP["P0"]  # to camera TX

# classify, detect
MODE = "classify"
OPTION = {"kmodel_path": "/data/road.kmodel", "labels": ["left", "right", "stop"]}

uart = UART(UART_ID, baudrate=1152000, tx=Pin(TX_GPIO), rx=Pin(RX_GPIO),
            rxbuf=4096, timeout=0)
try:
    camera = K230(uart)
    camera.connect(timeout_ms=10000)
    camera.set_mode(MODE, OPTION)
    while True:
        result = camera.read(timeout_ms=100)
        if result is not None:
            print(MODE, result if result else "No target")
finally:
    uart.deinit()
