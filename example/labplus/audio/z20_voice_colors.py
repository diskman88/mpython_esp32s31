# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0
"""Z20 offline color commands. Run with both ESP-SR models in /flash/models/."""

import errno
import gc
import time

import audio
from audio import sr, tts
import lvgl as lv
import lvgl_port
from mpython import button_b

# Command IDs are one-based. MultiNet accepts space-separated pinyin.
COLORS = (
    ("hong se", "红色", 0xC22946),
    ("lv se", "绿色", 0x007958),
    ("lan se", "蓝色", 0x1855CA),
)


def start_listening():
    audio.set_volume(65)
    tts.generate("请说红色，绿色，或者蓝色")
    # Playback is asynchronous. sr.init releases the TTS database before
    # loading the recognizer, so the two large models never stay resident.
    start = time.ticks_ms()
    while True:
        try:
            sr.init(timeout=6000)
            return
        except OSError as exc:
            if exc.errno != getattr(errno, "EBUSY", 16) or time.ticks_diff(time.ticks_ms(), start) > 10000:
                raise
            time.sleep_ms(50)


def label(screen, text, y):
    item = lv.label(screen)
    item.set_style_text_color(lv.color_hex(0xFFFFFF), 0)
    item.set_text(text)
    item.align(lv.ALIGN.CENTER, 0, y)
    return item


def run():
    lvgl_port.init()
    try:
        screen = lv.screen_active()
        screen.set_style_bg_color(lv.color_hex(0x102039), 0)
        label(screen, "Z20  语音调色板", -84)
        label(screen, "红色    绿色    蓝色", -38)
        result = label(screen, "正在准备", 18)
        label(screen, "按 B 键退出", 86)
        time.sleep_ms(100)
        gc.collect()
        start_listening()
        try:
            for number, (pinyin, _, _) in enumerate(COLORS, 1):
                sr.add(number, pinyin)
            sr.update()
            result.set_text("请说颜色")
            result.center()
            print("Listening: 红色 / 绿色 / 蓝色")
            while not button_b.is_pressed():
                command = sr.get_latest_id()
                if 1 <= command <= len(COLORS):
                    _, name, color = COLORS[command - 1]
                    screen.set_style_bg_color(lv.color_hex(color), 0)
                    result.set_text("听到了：" + name)
                    result.center()
                    print(command, name)
                # Rearm after a match or timeout, without requiring "Hi ESP".
                if not sr.get_wakeup_flag():
                    sr.trigger_wakeup()
                time.sleep_ms(60)
        finally:
            sr.deinit()
    finally:
        lvgl_port.deinit()


if __name__ == "__main__":
    run()
