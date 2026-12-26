# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import time
import mpython as m

pads = (m.touchpad_p, m.touchpad_y, m.touchpad_t,
        m.touchpad_h, m.touchpad_o, m.touchpad_n)
print("A B | P Y T H O N")
for _ in range(100):
    print(m.button_a.status(), m.button_b.status(), [pad.read() for pad in pads])
    time.sleep_ms(100)
