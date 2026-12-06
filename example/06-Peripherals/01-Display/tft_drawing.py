# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: mPython drawing and Chinese text without starting LVGL.
from mpython import screen, screen_deinit
import time

try:
    screen.clear(0x0000)
    screen.rect(10, 10, 360, 140, 0xffff)
    screen.line(20, 130, 350, 130, 0x07e0)
    screen.fill_circle(320, 70, 24, 0xf800)
    screen.DispChar("你好，乐鑫！\n按键和图像示例", 20, 25, 0xffff)
    screen.show()
    while True:
        time.sleep_ms(100)
finally:
    screen_deinit()
