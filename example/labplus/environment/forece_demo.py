# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import mpython
import time
from forece import Forece

bus = mpython.i2c()
if 0x50 not in bus.scan():
    raise OSError("Missing device at 0x50")
dev = Forece(bus)
for _ in range(8):
    newtons, grams = dev.read()
    print(grams, "g", newtons, "N")
    time.sleep_ms(500)
