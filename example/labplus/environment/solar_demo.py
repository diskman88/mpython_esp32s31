# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import mpython
import time
from solar import SolarPanel

bus = mpython.i2c()
if 0x12 not in bus.scan():
    raise OSError("Missing device at 0x12")
dev = SolarPanel(bus)
for _ in range(12):
    values = dev.get_light_val()
    print(values, "peak index", values.index(max(values)))
    time.sleep_ms(500)
