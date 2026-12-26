# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import time
import lvgl as lv
import lvgl_port
from mpython import button_a, button_b

lvgl_port.init()
try:
    label = lv.label(lv.screen_active())
    count = 0
    last = False
    label.set_text("A +1   B Exit   0")
    label.center()
    while not button_b.is_pressed():
        pressed = button_a.is_pressed()
        if pressed and not last:
            count += 1
            label.set_text("A +1   B Exit   %d" % count)
        last = pressed
        time.sleep_ms(30)
finally:
    lvgl_port.deinit()
