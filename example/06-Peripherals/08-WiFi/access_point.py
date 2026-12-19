# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: replace the password before enabling the access point.
import network
import time

SSID = "Ledong-Max"
PASSWORD = "CHANGE_ME"

if PASSWORD == "CHANGE_ME":
    raise ValueError("Set a unique AP password before running")

ap = network.WLAN(network.AP_IF)
try:
    ap.active(True)
    ap.config(ssid=SSID, password=PASSWORD, authmode=ap.SEC_WPA_WPA2, channel=10)
    print("AP address:", ap.ifconfig())
    print("AP active for 30 seconds")
    time.sleep(30)
finally:
    ap.active(False)
