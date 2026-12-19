# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Ledong Max S31: preview a running LVGL screen. Stop with Ctrl-C."""
import time

import lvgl as lv
import lvgl_port

lvgl_port.init()
try:
    label = lv.label(lv.screen_active())
    count = 0
    while True:
        label.set_text("LVGL preview %d" % count)
        label.align(lv.ALIGN.CENTER, 0, 0)
        # Yield for the scheduled LVGL refresh before publishing the screen.
        time.sleep_ms(500)
        lvgl_port.flush()
        count += 1
finally:
    lvgl_port.deinit()
