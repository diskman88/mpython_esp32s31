# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max: connect GPIO42 to an LED and series resistor, then to GND.
from machine import PWM, Pin
from mpython import PIN_MAP
import time

led = PWM(Pin(PIN_MAP["P0"]), freq=1000, duty_u16=0)
try:
    while True:
        for duty in range(0, 1024, 16):
            led.duty_u16(duty * 65535 // 1023)
            time.sleep_ms(20)
        for duty in range(1023, -1, -16):
            led.duty_u16(duty * 65535 // 1023)
            time.sleep_ms(20)
finally:
    led.deinit()
