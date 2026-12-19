# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import time
import display
import image
import mpython

lcd = display.Display()
try:
    lux = mpython.light.read()
    hpa = mpython.barometer.read()[1] / 100
    text = "%.1f lx / %.1f hPa" % (lux, hpa)
    print(text)
    img = image.Image(lcd.width(), lcd.height(), image.RGB565)
    img.clear()
    img.draw_string_utf8(4, 4, text, color=0xffff)
    img.draw_qrcode(4, 36, text, scale=4)
    lcd.write(img, fit=False)
    time.sleep(5)
finally:
    try:
        lcd.deinit()
    finally:
        mpython.deinit()
