# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import audio

blocks = [bytearray(1280) for _ in range(50)]
audio.init("record")
try:
    print("Speak now")
    for block in blocks:
        audio.readinto(block)
finally:
    audio.deinit()

audio.init("play")
try:
    audio.volume(25)
    for block in blocks:
        audio.write(block)
finally:
    audio.deinit()
