# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import audio

audio.recorder_init()
try:
    audio.record('/recording.opus', 3)  # Replaces an existing file.
finally:
    audio.recorder_deinit()
