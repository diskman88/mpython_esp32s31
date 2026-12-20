# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import mpython
import time
from paj7620 import PAJ7620

bus = mpython.i2c()
if 0x73 not in bus.scan():
    raise OSError("Missing device at 0x73")
profile = None  # Replace with the vendor list of (register, value) pairs.
dev = PAJ7620(bus, profile=profile)
print("chip", hex(dev.paj7620ReadReg(0, 1)[0]))
if profile:
    for _ in range(50):
        print(dev.return_gesture())
        time.sleep_ms(100)
else:
    print("ID only: supply the vendor profile to enable gestures")
