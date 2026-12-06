# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: LTR-308ALS illuminance and raw ADC value on board I2C0.
from mpython import light
import time

try:
    light.init()  # Default gain index 1: 3x.
    # To select another gain, first call light.deinit(), then create:
    # from mpython import LTR_308ALS, i2c
    # sensor = LTR_308ALS(i2c(), gain=0)  # Gain indices 0..4: 1x..18x.
    # Use sensor.init(), sensor.read(), sensor.read_raw(), sensor.deinit().
    while True:
        print("Light (lux):", light.read(), "raw:", light.read_raw())
        time.sleep_ms(1000)
finally:
    light.deinit()
