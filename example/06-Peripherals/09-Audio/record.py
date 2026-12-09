# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import audio

# Choose .wav, .ogg, or .opus; an existing file will be replaced.
FILE_NAME = '/recording.wav'
RECORD_SECONDS = 3

audio.recorder_init()
try:
    audio.record(FILE_NAME, RECORD_SECONDS)
    print('Recorded:', FILE_NAME)
finally:
    audio.recorder_deinit()
