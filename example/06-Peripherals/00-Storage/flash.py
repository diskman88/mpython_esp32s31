# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import os

print("Flash files:", os.listdir("/flash"))
path = "/flash/esp_vision_example.txt"

with open(path, "w") as file:
    file.write("hello esp-vision\n")

with open(path, "r") as file:
    print("read:", file.read().strip())
