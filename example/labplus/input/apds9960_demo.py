# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import mpython
import time
from apds9960 import Gesture

bus = mpython.i2c()
if 0x39 not in bus.scan():
    raise OSError("Missing device at 0x39")
dev = Gesture(bus)
try:
    dev.enableGestureSensor()
    for _ in range(100):
        if dev.isGestureAvailable():
            print(dev.readGesture())
        time.sleep_ms(100)
finally:
    dev.disablePower()
