# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import time
from mpython import light, sound

try:
    for _ in range(50):
        lux, raw = light.read()
        samples = [sound.read() for _ in range(64)]
        print("lux", lux, "light raw", raw, "sound p-p", max(samples) - min(samples))
        time.sleep_ms(200)
finally:
    light.deinit()
