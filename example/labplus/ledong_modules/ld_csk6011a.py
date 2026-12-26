# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""CSK6011A 离线语音合成 · 接线实验。主控 TX 接模块 RX，主控 RX 接模块 TX。串口默认 115200，实物配置为 9600 时同步修改。中文先在电脑上转 GB2312 字节，等播完再发下一条。"""

from machine import Pin, UART
from csk6011a import SpeechSynthesis
import time


def run(tx, rx, port=1, baud=115200):
    uart = UART(port, baud, tx=Pin(tx), rx=Pin(rx), stop=1, timeout=200, timeout_char=20)
    try:
        SpeechSynthesis(uart).play(b"\xc4\xe3\xba\xc3")  # 你好
        time.sleep_ms(1000)
    finally:
        uart.deinit()
