# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: scroll the framebuffer and clear the newly exposed area.
import display
import image
import time

lcd = display.Display()
try:
    img = image.Image(lcd.width(), lcd.height(), image.RGB565)
    img.clear()
    img.draw_string_utf8(20, 20, "滚动演示", color=0xffff)
    img.draw_rectangle(20, 70, 100, 60, color=0x07e0, fill=True)
    lcd.write(img, fit=False)
    time.sleep_ms(1000)
    for _ in range(30):
        img.scroll(4, 0)
        # scroll leaves exposed pixels unchanged; clear the left strip.
        img.draw_rectangle(0, 0, 4, img.height(), color=0, fill=True)
        lcd.write(img, fit=False)
        time.sleep_ms(50)
    while True:
        time.sleep_ms(100)
finally:
    lcd.deinit()
