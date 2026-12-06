# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: the callable facade exposes the native screen controls.
from mpython import screen, screen_deinit
import image
import time

lcd = screen(backlight=100)
try:
    print("Screen:", lcd.width(), lcd.height())
    print("Backlight:", lcd.backlight())
    lcd.clear()
    frame = image.Image(120, 70, image.RGB565)
    frame.draw_rectangle(0, 0, 120, 70, color=0x001f, fill=True)
    frame.draw_string(8, 20, "Native write", color=0xffff)
    lcd.write(frame, x=20, y=20, fit=False)
    time.sleep_ms(1000)
    screen.clear(0x0000)
    screen.DispChar("背光调节", 20, 20, 0xffff)
    screen.show()
    for brightness in (100, 60, 30, 60, 100):
        lcd.backlight(brightness)
        time.sleep_ms(800)
finally:
    lcd.backlight(100)
    screen_deinit()
