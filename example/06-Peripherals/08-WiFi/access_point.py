# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: replace the password before enabling the access point.
from mpython import wifi
import time

SSID = "Ledong-Max"
PASSWORD = "CHANGE_ME"

if PASSWORD == "CHANGE_ME":
    raise ValueError("Set a unique AP password before running")

network = wifi()
try:
    network.enable_APWiFi(SSID, PASSWORD, channel=10)
    print("AP address:", network.ap.ifconfig())
    print("AP active for 30 seconds")
    time.sleep(30)
finally:
    network.disable_APWiFi()
