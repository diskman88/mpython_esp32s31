# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import time
import mpython as m

for _ in range(100):
    print(m.button_a.status(), m.button_b.status(), m.touch_keys())
    time.sleep_ms(100)
