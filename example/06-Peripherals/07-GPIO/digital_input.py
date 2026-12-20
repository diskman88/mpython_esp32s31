# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max: connect a switch between GPIO42 and GND.
from machine import Pin
from mpython import PIN_MAP
import time

switch = Pin(PIN_MAP["P0"], Pin.IN, Pin.PULL_UP)
while True:
    print("GPIO42 level:", switch.value())
    time.sleep_ms(200)
