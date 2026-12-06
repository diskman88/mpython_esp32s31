# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: draw Chinese directly on an image, without starting LVGL.
import display
import image
import time

lcd = display.Display(backlight=100)
try:
    frame = image.Image(lcd.width(), lcd.height(), image.RGB565)
    frame.clear()
    frame.draw_rounded_rectangle(10, 10, 360, 130, 18, color=(0, 128, 255))
    frame.draw_polygon([(30, 155), (80, 215), (130, 155)], color=(255, 255, 0), fill=True)
    frame.draw_string_utf8(20, 20, "你好，乐鑫！\n图像中文显示", color=(255, 255, 255))
    lcd.write(frame, fit=False)
    while True:
        time.sleep_ms(100)
finally:
    lcd.deinit()
