# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""WS2812 RGB 灯带 / 灯环 · 接线实验。count 按实物填 1、4、7 或 24。仅第一颗短暂亮红。单线时序。核对灯珠数量、电平和总电流，按需独立供电。"""

from machine import Pin
from neopixel import NeoPixel
import time


def run(gpio, count):
    pixels = NeoPixel(Pin(gpio), count)
    try:
        pixels[0] = (8, 0, 0)
        pixels.write()
        time.sleep_ms(500)
    finally:
        pixels.fill((0, 0, 0))
        pixels.write()
