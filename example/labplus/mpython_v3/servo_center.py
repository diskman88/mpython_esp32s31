# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""mPython V3: connect the unloaded servo signal to P0. Verify power and pulse limits first."""
import time
from machine import Pin
from mpython import BUZZER_PIN, PIN_MAP
from servo import Servo

# Older mPython V3 builds need this explicit mute. Stop any buzzer PWM first.
Pin(BUZZER_PIN, Pin.OUT, value=0)
arm = Servo(PIN_MAP["P0"], min_us=1000, max_us=2000)
try:
    for angle in (90, 80, 100, 90):
        arm.write_angle(angle)
        time.sleep_ms(800)
finally:
    arm.deinit()
