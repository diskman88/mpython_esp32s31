# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

from servo import Servo
import time

arm = Servo(42, min_us=1000, max_us=2000)
try:
    for angle in (90, 80, 100, 90):
        arm.write_angle(angle)
        time.sleep_ms(800)
finally:
    arm.deinit()
