# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Z20: native drawing and Chinese text without starting LVGL.
import display
import image
import time

lcd = display.Display()
try:
    img = image.Image(lcd.width(), lcd.height(), image.RGB565)
    img.clear()
    img.draw_rectangle(10, 10, 300, 140, 0xffff)
    img.draw_line(20, 130, 295, 130, 0x07e0)
    img.draw_circle(265, 70, 24, color=0xf800, fill=True)
    img.draw_string_utf8(20, 25, "你好，乐鑫！\n按键和图像示例", color=0xffff)
    lcd.write(img, fit=False)
    while True:
        time.sleep_ms(100)
finally:
    lcd.deinit()
