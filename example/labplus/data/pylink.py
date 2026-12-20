# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

from helloFly import pyLink_pack, unpack

payload = bytes((10, 20, 30))
frame = pyLink_pack(1, payload)
print("wire", frame)
kind, body = unpack(frame)
print(kind, list(body))
