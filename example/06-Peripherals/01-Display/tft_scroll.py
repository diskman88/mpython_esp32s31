# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: scroll the framebuffer and clear the newly exposed area.
from mpython import screen, screen_deinit
import time

try:
    screen.fill(0x0000)
    screen.DispChar("滚动演示", 20, 20, 0xffff)
    screen.fill_rect(20, 70, 100, 60, 0x07e0)
    screen.show()
    time.sleep_ms(1000)
    for _ in range(30):
        screen.scroll(4, 0)
        # scroll leaves exposed pixels unchanged; clear the left strip.
        screen.fill_rect(0, 0, 4, screen.lcd_height, 0x0000)
        screen.show()
        time.sleep_ms(50)
    while True:
        time.sleep_ms(100)
finally:
    screen_deinit()
