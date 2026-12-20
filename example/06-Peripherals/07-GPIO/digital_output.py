# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max: connect GPIO42 to an LED and series resistor, then to GND.
from machine import Pin
from mpython import PIN_MAP
import time

led = Pin(PIN_MAP["P0"], Pin.OUT, value=0)
try:
    while True:
        led.value(1)
        time.sleep_ms(500)
        led.value(0)
        time.sleep_ms(500)
finally:
    led.value(0)
