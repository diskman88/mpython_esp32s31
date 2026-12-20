# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import struct
import binascii

raw = struct.pack("<Hh", 7, 235)
text = binascii.b2a_base64(raw).strip()
print(text)
number, tenths = struct.unpack("<Hh", binascii.a2b_base64(text))
print(number, tenths / 10)
