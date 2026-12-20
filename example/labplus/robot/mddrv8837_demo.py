# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import mpython
import time
from mddrv8837 import MDDRV8837

bus = mpython.i2c()
if 0x20 not in bus.scan():
    raise OSError("Missing device at 0x20")
dev = MDDRV8837(bus)
dev.begin()
try:
    dev.set_motor(1, 60)
    time.sleep_ms(400)
finally:
    dev.stop_motor(1)
