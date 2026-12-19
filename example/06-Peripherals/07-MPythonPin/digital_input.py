# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: connect a switch between GPIO42 and GND.
from machine import Pin
from mpython import MPythonPin, PinMode
import time

switch = MPythonPin(42, PinMode.IN, pull=Pin.PULL_UP)
try:
    while True:
        print("GPIO42 level:", switch.read_digital())  # Pressed: 0; released: 1.
        time.sleep_ms(200)
finally:
    switch.deinit()
