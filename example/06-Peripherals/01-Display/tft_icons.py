# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: decode and draw reference mPython built-in icons.
from mpython import screen, screen_deinit
import time

try:
    screen.clear(0)
    for icon_id, x, y in ((0, 20, 50), (72, 20, 150)):
        width, height, pixels = screen.decode_png_internal(icon_id)
        screen.bitmap(x, y, pixels, width, height)
    screen.DispChar("内置图标", 20, 15, 0xffff)
    screen.show()
    while True:
        time.sleep_ms(100)
finally:
    screen_deinit()
