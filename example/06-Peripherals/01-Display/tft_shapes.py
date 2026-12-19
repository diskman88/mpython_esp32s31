# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: RGB565 image drawing primitives.
import display
import image
import time

BLACK, WHITE = 0x0000, 0xffff
RED, GREEN, BLUE = 0xf800, 0x07e0, 0x001f
YELLOW, CYAN, MAGENTA = 0xffe0, 0x07ff, 0xf81f

lcd = display.Display()
try:
    img = image.Image(lcd.width(), lcd.height(), image.RGB565)
    print("Screen:", img.width(), img.height())
    img.clear()
    img.draw_rectangle(10, 10, 160, 90, color=BLUE, fill=True)
    img.draw_rectangle(10, 10, 160, 90, color=WHITE)
    img.draw_rectangle(180, 10, 100, 90, color=GREEN, fill=True)  # Filled rectangle.
    img.set_pixel(20, 20, RED)
    print("Pixel RGB565:", hex(img.get_pixel(20, 20, rgbtuple=False)))
    img.draw_line(20, 50, 149, 50, color=YELLOW)
    img.draw_line(90, 20, 90, 89, color=CYAN)
    img.draw_line(10, 110, 280, 150, WHITE)

    img.draw_circle(65, 220, 40, RED)
    img.draw_circle(165, 220, 40, color=GREEN, fill=True)
    img.draw_circle_quadrants(265, 220, 40, 1 | 4, YELLOW)
    img.draw_circle_quadrants(365, 220, 40, 2 | 8, CYAN)
    img.draw_triangle(15, 300, 115, 300, 65, 380, WHITE)
    img.draw_triangle(145, 300, 245, 300, 195, 380, color=MAGENTA, fill=True)
    img.draw_rounded_rectangle(270, 300, 150, 80, 16, GREEN)
    img.draw_rounded_rectangle(270, 390, 150, 80, 16, CYAN)
    img.draw_ellipse(80, 450, 55, 30, 0, color=YELLOW)
    img.draw_ellipse(205, 450, 55, 30, 0, color=RED, fill=True)

    points = [(40, 520), (110, 530), (130, 585), (60, 595), (30, 555)]
    img.draw_polygon(points, color=CYAN)
    img.draw_polygon([(x + 140, y) for x, y in points], color=GREEN, fill=True)
    img.draw_string_utf8(20, 630, "图形绘制", color=WHITE)
    lcd.write(img, fit=False)
    while True:
        time.sleep_ms(100)
finally:
    lcd.deinit()
