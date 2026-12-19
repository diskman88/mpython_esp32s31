# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: explicitly create and release a native display.
import display
import image
import time

lcd = display.Display(backlight=80)
try:
    img = image.Image(lcd.width(), lcd.height(), image.RGB565)
    img.clear()
    img.draw_string_utf8(20, 20, "手动管理显示屏", color=0xffff)
    lcd.write(img, fit=False)
    while True:
        time.sleep_ms(100)
finally:
    lcd.deinit()
