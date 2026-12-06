# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: SPL06 temperature in °C and pressure in Pa.
from mpython import barometer
import time

try:
    barometer.init()  # Optional alternate chip address: barometer.init(0x77).
    while True:
        temperature, pressure = barometer.read()
        print("Temperature (°C):", temperature, "pressure (Pa):", pressure)
        time.sleep_ms(1000)
finally:
    barometer.deinit()
