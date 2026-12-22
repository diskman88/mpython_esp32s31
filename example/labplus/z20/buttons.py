# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import time
from mpython import button_a, button_b

for _ in range(50):
    print("A", button_a.status(), "B", button_b.status())
    time.sleep_ms(100)
