# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import mpython
import time
from ambient_light import AmbientLight

bus = mpython.i2c()
if 0x23 not in bus.scan():
    raise OSError("Missing device at 0x23")
dev = AmbientLight(bus)
for _ in range(10):
    print(dev.getLight())
    time.sleep_ms(300)
