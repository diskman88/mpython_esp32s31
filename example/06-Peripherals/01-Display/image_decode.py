# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31. Try a baseline JPEG, then a non-interlaced 8-bit PNG.
import display
import errno
import image
import time

for path in ("/flash/photo.jpg", "/flash/photo.png"):
    try:
        img = image.load(path, background=0xffff)
    except OSError as exc:
        if exc.args[0] != errno.ENOENT:
            raise
        continue
    print(path, img.width(), img.height())
    break
else:
    # Keep the example runnable without uploading a file. fit=True enlarges
    # the four pixels of this PNG into red, green, blue and white blocks.
    print("未找到 /flash/photo.jpg 或 /flash/photo.png，显示内置 PNG 测试图。")
    png = (b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x02\x00\x00\x00\x02'
           b'\x08\x06\x00\x00\x00r\xb6\r$\x00\x00\x00\x12IDATx\x9cc\xf8\xcf\xc0'
           b'\xf0\x1f\x0c\x814\x18\x00\x00I\xc8\t\xf7\xf9\xab\xb6\r'
           b'\x00\x00\x00\x00IEND\xaeB`\x82')
    img = image.load(png)

lcd = display.Display()
try:
    lcd.write(img, fit=True)
    while True:
        time.sleep_ms(100)
finally:
    lcd.deinit()
