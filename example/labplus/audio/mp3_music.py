# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import audio
import time

SOURCE = "/flash/music/orbit.mp3"
audio.player_init()
try:
    audio.set_volume(25)
    audio.play(SOURCE)
    start = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), start) < 30000:
        status = audio.player_status()
        if status == 4:
            print("Finished")
            break
        if status in (3, 5):
            raise OSError("Playback stopped or failed", status)
        time.sleep_ms(100)
finally:
    try:
        audio.stop()
    finally:
        audio.player_deinit()
