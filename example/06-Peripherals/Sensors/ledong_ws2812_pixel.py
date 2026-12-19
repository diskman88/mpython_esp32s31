# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# 示例按 10 颗灯珠、GPIO42 数据输出编写。按实际长度调整，先核对电平与供电。
import time
from machine import Pin
from neopixel import NeoPixel

strip = NeoPixel(Pin(42, Pin.OUT), 10)
try:
    strip[0] = (10, 0, 0)
    strip.write()
    time.sleep_ms(1000)
finally:
    strip.fill((0, 0, 0))
    strip.write()
