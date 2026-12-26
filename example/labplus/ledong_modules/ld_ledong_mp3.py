# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""WT2003H4-16S 音乐播放模块 · 接线实验。主控 TX 接模块 RX，主控 RX 接模块 TX。外接播放器自带存储。串口 9600，8N2，按曲目编号播放。"""

from machine import Pin, UART
from ledong_mp3 import MP3
import time


def run(tx, rx, port=1, baud=9600):
    uart = UART(port, baud, tx=Pin(tx), rx=Pin(rx), stop=2, timeout=200, timeout_char=20)
    try:
        player = MP3(uart)
        player.volume(20)
        try:
            player.play(1)
            time.sleep_ms(3000)
        finally:
            player.stop()
    finally:
        uart.deinit()
