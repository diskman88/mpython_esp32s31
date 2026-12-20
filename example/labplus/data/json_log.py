# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import json
import os
import time
from mpython import light

name = "lesson-light.jsonl"
if name in os.listdir("/flash"):
    raise OSError("Choose a new file name")
path = "/flash/" + name
light.init()
try:
    with open(path, "w") as out:
        for i in range(5):
            out.write(json.dumps({"seq": i, "lux": light.read()}) + "\n")
            time.sleep_ms(500)
finally:
    light.deinit()
with open(path) as src:
    for line in src:
        print(json.loads(line))
