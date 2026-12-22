# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Raise the wheels before running. Test M1 and M2 separately."""
import time
from microbit_shield import M1, M2, motor

try:
    motor.stop()
    for channel in (M1, M2):
        for speed in (40, -40):
            print("M%d" % channel, "speed", speed)
            motor.set_speed(channel, speed)
            time.sleep_ms(800)
            motor.stop(channel)
            time.sleep_ms(1000)
finally:
    motor.stop()
print("M1/M2 stopped")
