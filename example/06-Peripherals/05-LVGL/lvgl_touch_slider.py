# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Requires a LABPLUS Ledong Max S31 firmware built with
# ESP_VISION_ENABLE_LVGL_EXPERIMENTAL=ON. Drag the slider with one finger.
import time
import lvgl as lv
import lvgl_port


def run():
    """Display the current value of a touchscreen-controlled LVGL slider."""
    lvgl_port.init()
    try:
        title = lv.label(lv.screen_active())
        title.set_text("Touch slider")
        title.align(lv.ALIGN.CENTER, 0, -120)

        value = lv.label(lv.screen_active())
        value.set_text("Value: 50")
        value.align(lv.ALIGN.CENTER, 0, -55)

        slider = lv.slider(lv.screen_active())
        slider.set_size(360, 40)
        slider.set_range(0, 100)
        # The second argument is the LVGL animation duration in milliseconds.
        slider.set_value(50, 0)
        slider.align(lv.ALIGN.CENTER, 0, 25)

        def value_changed(event):
            value.set_text("Value: %d" % slider.get_value())

        slider.add_event_cb(value_changed, lv.EVENT.VALUE_CHANGED, None)

        while True:
            time.sleep_ms(100)
    finally:
        lvgl_port.deinit()


if __name__ == "__main__":
    run()
