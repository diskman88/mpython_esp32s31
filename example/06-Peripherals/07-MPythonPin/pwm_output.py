# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: connect GPIO42 to an LED and series resistor, then to GND.
from mpython import MPythonPin, PinMode
import time

led = MPythonPin(42, PinMode.PWM)
try:
    while True:
        for duty in range(0, 1024, 16):
            led.write_analog(duty, freq=1000)
            time.sleep_ms(20)
        for duty in range(1023, -1, -16):
            led.write_analog(duty, freq=1000)
            time.sleep_ms(20)
finally:
    led.deinit()
