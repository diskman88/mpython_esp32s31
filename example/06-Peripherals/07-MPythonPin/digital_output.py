# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: connect GPIO42 to an LED and series resistor, then to GND.
from mpython import MPythonPin, PinMode
import time

led = MPythonPin(42, PinMode.OUT)
try:
    while True:
        led.write_digital(1)
        time.sleep_ms(500)
        led.write_digital(0)
        time.sleep_ms(500)
finally:
    led.write_digital(0)
    led.deinit()
