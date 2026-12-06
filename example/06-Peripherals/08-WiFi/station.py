# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: replace these placeholders before running the example.
from mpython import wifi, try_connect_wifi

SSID = "YOUR_WIFI_NAME"
PASSWORD = "YOUR_WIFI_PASSWORD"

if SSID == "YOUR_WIFI_NAME":
    raise ValueError("Set SSID and PASSWORD before running")

network = wifi()
if try_connect_wifi(network, SSID, PASSWORD, 3):
    print("Connected:", network.sta.ifconfig())
    # Use the connection here. It remains active after this script finishes.
    # When finished, call network.disconnectWiFi() to disconnect and disable STA.
else:
    print("Wi-Fi connection failed")
