# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Requires a LABPLUS Ledong Max S31 firmware built with
# ESP_VISION_ENABLE_LVGL_EXPERIMENTAL=ON. Tap +1 to increment, or Reset.
import time
import lvgl as lv
import lvgl_port


def run():
    """Count touchscreen button presses with LVGL callbacks."""
    lvgl_port.init()
    try:
        count = [0]

        value = lv.label(lv.screen_active())
        value.set_text("Count: 0")
        value.align(lv.ALIGN.CENTER, 0, -150)

        increment = lv.button(lv.screen_active())
        increment.set_size(260, 120)
        increment.align(lv.ALIGN.CENTER, 0, -30)
        increment_label = lv.label(increment)
        increment_label.set_text("+1")
        increment_label.center()

        reset = lv.button(lv.screen_active())
        reset.set_size(260, 90)
        reset.align(lv.ALIGN.CENTER, 0, 110)
        reset_label = lv.label(reset)
        reset_label.set_text("Reset")
        reset_label.center()

        def update_value():
            value.set_text("Count: %d" % count[0])

        def increment_clicked(event):
            count[0] += 1
            update_value()

        def reset_clicked(event):
            count[0] = 0
            update_value()

        increment.add_event_cb(increment_clicked, lv.EVENT.CLICKED, None)
        reset.add_event_cb(reset_clicked, lv.EVENT.CLICKED, None)

        while True:
            time.sleep_ms(100)
    finally:
        lvgl_port.deinit()


if __name__ == "__main__":
    run()
