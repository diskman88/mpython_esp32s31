# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max: connect an analog source to GPIO42, observing ADC voltage limits.
from machine import ADC, Pin
from mpython import PIN_MAP
import time

sensor = ADC(Pin(PIN_MAP["P0"]))
try:
    while True:
        print("GPIO42 (mV):", sensor.read_uv() // 1000)
        time.sleep_ms(500)
finally:
    sensor.deinit()
