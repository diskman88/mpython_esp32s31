# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: QMI8658 angular velocity in degrees per second.
from mpython import MOTION, gyroscope, imu
import time

try:
    gyroscope.set_range(MOTION.Gyroscope.RANGE_256_DPS)
    # Optional: set_ODR() selects the QMI8658 output-data-rate register value.
    # gyroscope.set_ODR(6)
    # set_offset() saves degree/s offsets to NVS. Uncomment after calibration:
    # gyroscope.set_offset(x=0.0, y=0.0, z=0.0)
    # gyroscope.get_nvs_offset() reloads saved values from NVS.
    # gyroscope.set_nvs_offset("x", 0.0) writes one saved value.
    while True:
        print("Gyroscope (deg/s):", gyroscope.get_x(),
              gyroscope.get_y(), gyroscope.get_z())
        time.sleep_ms(1000)
finally:
    imu.deinit()
