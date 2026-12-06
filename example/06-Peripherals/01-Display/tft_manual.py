# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: explicitly create and release a TFT_displayer instance.
from mpython import TFT_displayer
import time

screen = TFT_displayer(backlight=80)
try:
    screen.clear(0x0000)
    screen.DispChar("手动管理显示屏", 20, 20, 0xffff)
    screen.show()
    while True:
        time.sleep_ms(100)
finally:
    screen.deinit()
