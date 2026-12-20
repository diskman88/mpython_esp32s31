# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import audio
import os

path = "/flash/lesson.wav"
if "lesson.wav" in os.listdir("/flash"):
    raise OSError("Choose a new file name")

audio.recorder_init()
try:
    print("Speak for 3 seconds")
    audio.record(path, 3)
finally:
    audio.recorder_deinit()
print(path, os.stat(path)[6])
