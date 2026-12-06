# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Requires a LABPLUS Ledong Max S31 firmware built with
# ESP_VISION_ENABLE_LVGL_EXPERIMENTAL=ON. Press Ctrl-C to stop.
import time
import lvgl as lv
import lvgl_port


def run():
    """Update an LVGL label once per second with the local time."""
    lvgl_port.init()
    try:
        heading = lv.label(lv.screen_active())
        heading.set_text("ESP-VISION clock")
        heading.align(lv.ALIGN.CENTER, 0, -48)

        clock = lv.label(lv.screen_active())
        clock.align(lv.ALIGN.CENTER, 0, 0)

        while True:
            now = time.localtime()
            clock.set_text("%02d:%02d:%02d" % (now[3], now[4], now[5]))
            time.sleep_ms(1000)
    finally:
        lvgl_port.deinit()


if __name__ == "__main__":
    run()
