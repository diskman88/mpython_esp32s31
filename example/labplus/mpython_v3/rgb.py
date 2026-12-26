# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import time
from mpython import rgb

try:
    for i, color in enumerate(((20, 0, 0), (0, 20, 0), (0, 0, 20))):
        rgb[i] = color
        rgb.write()
        time.sleep_ms(500)
    time.sleep_ms(1000)
finally:
    rgb.fill((0, 0, 0))
    rgb.write()
