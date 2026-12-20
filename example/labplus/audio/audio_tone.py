# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import audio
import math
import struct

block = bytearray(400 * 4)
for i in range(400):
    sample = int(3000 * math.sin(2 * math.pi * 440 * i / 16000))
    struct.pack_into("<hh", block, 4 * i, sample, sample)

audio.init("play")
try:
    audio.volume(20)
    for _ in range(20):
        audio.write(block)
finally:
    audio.deinit()
