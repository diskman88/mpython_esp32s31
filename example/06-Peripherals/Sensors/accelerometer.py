# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: QMI8658 acceleration in g and roll/pitch in degrees.
from mpython import MOTION, accelerometer, imu
import time

try:
    accelerometer.set_range(MOTION.Accelerometer.RANGE_2G)
    # Optional: set_resolution() selects the QMI8658 ODR register value.
    # accelerometer.set_resolution(6)  # ODR code 6
    # set_offset() saves g offsets to NVS. Uncomment only after calibration:
    # accelerometer.set_offset(x=0.0, y=0.0, z=0.0)
    # accelerometer.get_nvs_offset() reloads saved values from NVS.
    # accelerometer.set_nvs_offset("x", 0.0) writes one saved value.
    # MOTION().get_fw_version() reads the QMI8658 firmware version bytes.
    # wom_config() / irq() are unavailable: no IMU interrupt is connected.
    while True:
        print("Acceleration (g):", accelerometer.get_x(),
              accelerometer.get_y(), accelerometer.get_z())
        print("Roll, pitch (degrees):", accelerometer.roll_pitch_angle())
        time.sleep_ms(1000)
finally:
    imu.deinit()
