# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import time
import lvgl as lv
import lvgl_port

lvgl_port.init()
try:
    button = lv.button(lv.screen_active())
    button.set_size(240, 120)
    button.center()
    label = lv.label(button)
    label.set_text("Touch me")
    label.center()

    def clicked(event):
        label.set_text("Clicked!")
        label.center()

    button.add_event_cb(clicked, lv.EVENT.CLICKED, None)
    while True:
        time.sleep_ms(100)
finally:
    lvgl_port.deinit()
