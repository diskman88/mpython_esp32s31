# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import time
from water_level import WaterLevelSensor

THRESHOLD = 1500
probe = WaterLevelSensor(42)
try:
    probe.set_threshold(THRESHOLD)
    for _ in range(20):
        print(probe.get_raw_val(), probe.detect())
        time.sleep_ms(500)
finally:
    probe.deinit()
