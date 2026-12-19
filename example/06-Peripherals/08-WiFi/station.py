# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: replace these placeholders before running the example.
import network
import time

SSID = "YOUR_WIFI_NAME"
PASSWORD = "YOUR_WIFI_PASSWORD"

if SSID == "YOUR_WIFI_NAME":
    raise ValueError("Set SSID and PASSWORD before running")

sta = network.WLAN(network.STA_IF)
sta.active(True)
if not sta.isconnected():
    sta.connect(SSID, PASSWORD)
    start = time.ticks_ms()
    while not sta.isconnected():
        if time.ticks_diff(time.ticks_ms(), start) >= 10000:
            sta.disconnect()
            raise OSError("Wi-Fi connection timed out")
        time.sleep_ms(100)
print("Connected:", sta.ifconfig())

# The connection stays active. Use sta.active(False) when finished with Wi-Fi.
