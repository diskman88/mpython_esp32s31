# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Requires a LABPLUS Ledong Max S31 firmware built with
# ESP_VISION_ENABLE_LVGL_EXPERIMENTAL=ON. Press Ctrl-C to stop.
import time
import lvgl as lv
import lvgl_port


def run():
    """Show a minimal LVGL welcome screen."""
    lvgl_port.init()
    try:
        title = lv.label(lv.screen_active())
        title.set_text("Hello, ESP-VISION!")
        title.align(lv.ALIGN.CENTER, 0, -24)

        subtitle = lv.label(lv.screen_active())
        subtitle.set_text("LVGL is ready")
        subtitle.align(lv.ALIGN.CENTER, 0, 24)

        while True:
            time.sleep_ms(100)
    finally:
        lvgl_port.deinit()


if __name__ == "__main__":
    run()
