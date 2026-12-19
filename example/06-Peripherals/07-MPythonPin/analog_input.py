# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: connect an analog source to GPIO42, observing ADC voltage limits.
from mpython import MPythonPin, PinMode
import time

sensor = MPythonPin(42, PinMode.ANALOG)
try:
    while True:
        print("GPIO42 (mV):", sensor.read_analog_mv())
        time.sleep_ms(500)
finally:
    sensor.deinit()
