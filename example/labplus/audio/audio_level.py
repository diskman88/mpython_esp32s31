# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import audio
import time

audio.recorder_init()
try:
    for _ in range(80):
        print(audio.loudness())
        time.sleep_ms(100)
finally:
    audio.recorder_deinit()
