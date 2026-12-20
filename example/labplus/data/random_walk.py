# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import math
import random

x, y = 0.0, 0.0
for step in range(10):
    angle = random.random() * 2 * math.pi
    x += math.cos(angle)
    y += math.sin(angle)
    print(step + 1, x, y)
print("distance", math.sqrt(x * x + y * y))
