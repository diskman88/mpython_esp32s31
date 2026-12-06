# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: RGB565 framebuf primitives and mPython shape extensions.
from array import array
from mpython import screen, screen_deinit
import time

BLACK, WHITE = 0x0000, 0xffff
RED, GREEN, BLUE = 0xf800, 0x07e0, 0x001f
YELLOW, CYAN, MAGENTA = 0xffe0, 0x07ff, 0xf81f

try:
    screen.background_color(BLACK)
    print("Screen:", screen.lcd_width, screen.lcd_height)
    print("Buffer bytes:", len(screen.buffer), "background:", screen.background_color())
    screen.clear()  # Fill with the selected background color.
    screen.fill_rect(10, 10, 160, 90, BLUE)
    screen.rect(10, 10, 160, 90, WHITE)
    screen.rect(180, 10, 100, 90, GREEN, True)  # Filled rectangle.
    screen.pixel(20, 20, RED)
    print("Pixel RGB565:", hex(screen.pixel(20, 20)))
    screen.hline(20, 50, 130, YELLOW)
    screen.vline(90, 20, 70, CYAN)
    screen.line(10, 110, 280, 150, WHITE)

    screen.circle(65, 220, 40, RED)
    screen.fill_circle(165, 220, 40, GREEN)
    screen.quarter_circle(265, 220, 40, 1 | 4, YELLOW)
    screen.drawCircleHelper(365, 220, 40, 2 | 8, CYAN)  # Alias.
    screen.triangle(15, 300, 115, 300, 65, 380, WHITE)
    screen.fill_triangle(145, 300, 245, 300, 195, 380, MAGENTA)
    screen.round_rect(270, 300, 150, 80, 16, GREEN)
    screen.RoundRect(270, 390, 150, 80, 16, CYAN)  # Alias.
    screen.ellipse(80, 450, 55, 30, YELLOW)
    screen.ellipse(205, 450, 55, 30, RED, True)

    # poly uses a packed signed-short array of offsets relative to x, y.
    points = array('h', (0, 0, 70, 10, 90, 65, 20, 75, -10, 35))
    screen.poly(40, 520, points, CYAN)
    screen.poly(180, 520, points, GREEN, True)
    screen.DispChar("图形绘制", 20, 630, WHITE)
    screen.show()
    while True:
        time.sleep_ms(100)
finally:
    screen_deinit()
