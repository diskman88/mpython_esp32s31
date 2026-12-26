# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max and Ledong V2: run motor 1 briefly in each direction, then stop it.
from mpython import motor, deinit
import time

try:
    motor.set_speed(1, 50)
    time.sleep_ms(1000)
    motor.set_speed(1, 0)
    time.sleep_ms(500)
    motor.set_speed(1, -50)
    time.sleep_ms(1000)
finally:
    # Stops motors controlled by the shared controller and leaves I2C0 available.
    deinit()
