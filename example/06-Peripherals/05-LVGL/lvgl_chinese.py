# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Requires the experimental LVGL firmware with the Chinese default font.
# Tap the button to update the text; press Ctrl-C to stop.
import time
import lvgl as lv
import lvgl_port


def run():
    lvgl_port.init()
    try:
        count = [0]
        label = lv.label(lv.screen_active())
        label.set_text("你好，乐鑫！\n欢迎使用中文界面")
        label.align(lv.ALIGN.CENTER, 0, -100)

        button = lv.button(lv.screen_active())
        button.set_size(240, 100)
        button.center()
        button_label = lv.label(button)
        button_label.set_text("点击这里")
        button_label.center()

        def clicked(event):
            count[0] += 1
            label.set_text("点击次数：%d" % count[0])

        button.add_event_cb(clicked, lv.EVENT.CLICKED, None)
        while True:
            time.sleep_ms(100)
    finally:
        lvgl_port.deinit()


if __name__ == "__main__":
    run()
