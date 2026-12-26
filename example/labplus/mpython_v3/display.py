# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import display
import image
import time

lcd = display.Display()
try:
    frame = image.Image(lcd.width(), lcd.height(), image.RGB565)
    frame.clear()
    frame.draw_rectangle(0, 0, lcd.width(), lcd.height(), color=0xffff)
    frame.draw_string_utf8(32, 24, "你好，掌控板 3.0", color=0xffff)
    for i, color in enumerate((0xf800, 0x07e0, 0x001f)):
        frame.draw_rectangle(32 + i * 90, 92, 76, 44, color=color, fill=True)
    lcd.write(frame, fit=False)
    time.sleep_ms(5000)
finally:
    lcd.deinit()
