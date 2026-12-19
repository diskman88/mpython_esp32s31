# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31. Upload an 8-bit PNG or baseline JPEG and set its path here.
import display
import image
import time

path = "/flash/photo.jpg"  # Or "/flash/photo.png".
img = image.load(path, background=0xffff)
print(path, img.width(), img.height())

lcd = display.Display()
try:
    lcd.write(img)
    while True:
        time.sleep_ms(100)
finally:
    lcd.deinit()
