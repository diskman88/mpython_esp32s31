# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: connect a switch between P0 and GND.
from machine import Pin
from mpython import MPythonPin, PinMode
import time

switch = MPythonPin(0, PinMode.IN, pull=Pin.PULL_UP)
try:
    while True:
        print("P0 level:", switch.read_digital())  # Pressed: 0; released: 1.
        time.sleep_ms(200)
finally:
    switch.deinit()
