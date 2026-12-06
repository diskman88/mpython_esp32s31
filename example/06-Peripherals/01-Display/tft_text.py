# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: ASCII, shared Chinese font, and font-to-py-style glyphs.
from mpython import screen, screen_deinit
import time


class DemoFont:
    # Each row is one byte, with its five pixels in the most significant bits.
    glyphs = {
        'A': bytes((0x70, 0x88, 0x88, 0xf8, 0x88, 0x88, 0x88)),
        'B': bytes((0xf0, 0x88, 0x88, 0xf0, 0x88, 0x88, 0xf0)),
        ' ': bytes(7),
    }

    def get_ch(self, char):
        return self.glyphs.get(char, self.glyphs[' ']), 7, 5


try:
    screen.clear(0x0000)
    screen.text("ASCII framebuf text", 20, 20, 0xffff)
    screen.DispChar("中文：你好，乐鑫！", 20, 55, 0x07e0)
    screen.dispChar("小写别名与自动换行：你好世界", 20, 100, 0xffe0, True)
    screen.DispChar_font(DemoFont(), "AB BA", 20, 165, 0xf800)
    screen.DispChar("上方红色文字来自自定义字模", 20, 190, 0xffff)
    screen.show()
    while True:
        time.sleep_ms(100)
finally:
    screen_deinit()
