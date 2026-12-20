# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import mpython
from max30102 import MAX30102

bus = mpython.i2c()
if 0x57 not in bus.scan():
    raise OSError("Missing device at 0x57")
dev = MAX30102(bus)
try:
    dev.setup()
    red, ir = dev.read_sequential(16)
    print("red", red)
    print("IR", ir)
finally:
    dev.shutdown()
