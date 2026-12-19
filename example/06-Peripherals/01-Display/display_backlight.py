# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: native LCD backlight controls.
import display
import image
import time

lcd = display.Display()
try:
    img = image.Image(lcd.width(), lcd.height(), image.RGB565)
    print("Screen:", lcd.width(), lcd.height())
    print("Backlight:", lcd.backlight())
    lcd.clear()
    frame = image.Image(120, 70, image.RGB565)
    frame.draw_rectangle(0, 0, 120, 70, color=0x001f, fill=True)
    frame.draw_string(8, 20, "Native write", color=0xffff)
    lcd.write(frame, x=20, y=20, fit=False)
    time.sleep_ms(1000)
    img.clear()
    img.draw_string_utf8(20, 20, "背光调节", color=0xffff)
    lcd.write(img, fit=False)
    for brightness in (100, 60, 30, 60, 100):
        lcd.backlight(brightness)
        time.sleep_ms(800)
finally:
    lcd.backlight(100)
    lcd.deinit()
