# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import mpython
import time
from delvebit import DelveBit

bus = mpython.i2c()
if 0x6f not in bus.scan():
    raise OSError("Missing device at 0x6f")
dev = DelveBit(0x6f, bus)
for _ in range(10):
    print(dev.common_measure())
    time.sleep_ms(300)
