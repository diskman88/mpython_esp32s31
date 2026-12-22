# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import time
import mpython

try:
    for _ in range(20):
        ax, ay, az, gx, gy, gz = mpython.imu.read()
        print("m/s^2", ax, ay, az, "deg/s", gx, gy, gz)
        print("uT", mpython.magnetometer.read())
        time.sleep_ms(250)
finally:
    mpython.deinit()
