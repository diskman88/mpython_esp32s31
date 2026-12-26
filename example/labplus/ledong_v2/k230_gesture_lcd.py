# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0
"""AI Camera 4.0 (K230D) with the Ledong V2 P0/P1 socket. Hold B to exit."""

import time
import display
import image
from machine import UART, Pin
from mpython import PIN_MAP, button_b
from k230 import K230

NAMES = ("握拳", "五指", "手枪", "比心", "数字一", "数字六", "数字三", "点赞", "胜利手势")


def preview(camera, lcd):
    frame = image.Image(lcd.width(), lcd.height(), image.RGB565)
    stamp = updated = time.ticks_ms()
    count = 0
    name = ""
    while not button_b.is_pressed():
        result = camera.read(80)
        now = time.ticks_ms()
        if result is not None:
            count += 1
            idx = result.get("id", -1)
            name = NAMES[idx] if 0 <= idx < len(NAMES) else ""
            stamp = now
        if time.ticks_diff(now, updated) < 150:
            continue
        if time.ticks_diff(now, stamp) > 1200:
            name = ""
        updated = now
        frame.clear()
        frame.draw_string_utf8(12, 10, "外接相机   静态手势", color=0x07ff)
        frame.draw_string_utf8(12, 53, name or "请出示手势", color=0x07e0)
        frame.draw_string_utf8(12, 94, "五指   握拳   胜利手势", color=0xffff)
        frame.draw_string_utf8(12, 134, "B 退出", color=0x07ff)
        frame.draw_string(194, 141, "RX %d" % count, color=0xffff)
        lcd.write(frame, fit=False)


uart = UART(1, baudrate=1152000, tx=Pin(PIN_MAP["P1"]), rx=Pin(PIN_MAP["P0"]),
            rxbuf=4096, timeout=0)
try:
    camera = K230(uart)
    camera.connect(timeout_ms=10000)
    camera.set_mode("gesture")
    try:
        lcd = display.Display()
        try:
            preview(camera, lcd)
        finally:
            lcd.deinit()
    finally:
        camera.set_mode("preview")
finally:
    uart.deinit()
