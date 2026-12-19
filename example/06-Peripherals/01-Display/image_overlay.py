# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: transparent overlays, binary images and PNG decoding.
import image
import display
import time

# A complete 2x2 RGBA PNG, embedded so no external image file is required.
PNG = (b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x02\x00\x00\x00\x02'
       b'\x08\x06\x00\x00\x00r\xb6\r$\x00\x00\x00\x12IDATx\x9cc\xf8\xcf\xc0'
       b'\xf0\x1f\x0c\x814\x18\x00\x00I\xc8\t\xf7\xf9\xab\xb6\r'
       b'\x00\x00\x00\x00IEND\xaeB`\x82')

lcd = display.Display()
try:
    img = image.Image(lcd.width(), lcd.height(), image.RGB565)
    img.clear()
    img.draw_string_utf8(20, 10, "图片与缓冲区", color=0xffff)

    # A grayscale sprite indexes RGB565 colors and per-pixel opacity.
    sprite = image.Image(64, 64, image.GRAYSCALE)
    sprite.clear()
    sprite.draw_rectangle(8, 8, 48, 48, color=128, fill=True)
    sprite.draw_circle(32, 32, 20, color=255, fill=True)
    colors = image.Image(256, 1, image.RGB565)
    colors.clear()
    colors.set_pixel(128, 0, 0xf800)
    colors.set_pixel(255, 0, 0xffe0)
    opacity = image.Image(256, 1, image.GRAYSCALE)
    opacity.clear()
    opacity.draw_line(1, 0, 255, 0, color=255)
    img.draw_rectangle(20, 50, 80, 80, color=0x001f, fill=True)
    img.draw_image(sprite, 28, 58, color_palette=colors, alpha_palette=opacity)
    img.draw_image(sprite, 120, 58, color_palette=colors)

    # Binary pixels use the first and last entries of the color palette.
    mono = image.Image(32, 32, image.BINARY)
    mono.clear()
    mono.draw_rectangle(4, 4, 24, 24, color=1, fill=True)
    colors.set_pixel(0, 0, 0x001f)
    colors.set_pixel(255, 0, 0xffff)
    img.draw_image(mono, 330, 58, color_palette=colors)

    picture = image.Image(80, 64, image.RGB565)
    picture.draw_rectangle(0, 0, 80, 64, color=0x07e0, fill=True)
    picture.draw_line(0, 0, 79, 63, color=0xffff, thickness=3)
    img.draw_image(picture, 220, 58)
    # To draw a supported image file instead, use:
    # img.draw_image(image.Image("/flash/example.bmp"), 20, 380)

    pixels = image.load(PNG)
    img.draw_image(pixels, 20, 165)
    img.draw_image(pixels, 40, 155, x_scale=32, y_scale=32)
    img.draw_string_utf8(20, 250, "透明叠图 / 位图 / 图像 / PNG", color=0xffff, auto_wrap=True)
    lcd.write(img, fit=False)
    while True:
        time.sleep_ms(100)
finally:
    lcd.deinit()
