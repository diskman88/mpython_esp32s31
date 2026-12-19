# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: ASCII and UTF-8 text on an RGB565 image.
import display
import image
import time

lcd = display.Display()
try:
    img = image.Image(lcd.width(), lcd.height(), image.RGB565)
    img.clear()
    img.draw_string(20, 20, "ASCII text", color=0xffff)
    img.draw_string_utf8(20, 55, "中文：你好，乐鑫！", color=0x07e0)
    img.draw_string_utf8(20, 100, "使用原生图像接口绘制支持自动换行的中文文字", color=0xffe0, auto_wrap=True)
    lcd.write(img, fit=False)
    while True:
        time.sleep_ms(100)
finally:
    lcd.deinit()
