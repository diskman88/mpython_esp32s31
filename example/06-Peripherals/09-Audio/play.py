# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import audio
import time

# Select a local WAV, MP3, .ogg, or .opus file.
SOURCE = '/recording.wav'

audio.player_init()
try:
    audio.set_volume(50)
    audio.play(SOURCE)
    while True:
        status = audio.player_status()
        if status == 4:  # Finished.
            print('Playback finished')
            break
        if status in (3, 5):  # Stopped or failed.
            raise OSError('Playback stopped or failed: %d' % status)
        time.sleep_ms(100)
finally:
    try:
        audio.stop()
    finally:
        audio.player_deinit()
