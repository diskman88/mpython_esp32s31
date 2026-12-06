# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: magnetic field in mG and heading in degrees.
from mpython import magnetic, magnetometer
import time

try:
    # Optional: displays two instructions and samples each for 15 seconds.
    # Rotate the board as shown when running magnetic.calibrate().
    # magnetic.calibrate()
    # Optional: magnetic.peeling() captures the current field as a baseline.
    # magnetic.clear_peeling() removes that baseline.
    while True:
        print("Magnetic field (mG):", magnetic.get_x(), magnetic.get_y(), magnetic.get_z())
        print("Field strength (mG):", magnetic.get_field_strength())
        print("Heading (degrees):", magnetic.get_heading())
        time.sleep_ms(1000)
finally:
    magnetometer.deinit()
