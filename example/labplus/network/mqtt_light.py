# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import json
from mpython import light
import time
from siot import MqttClient
import network

sta = network.WLAN(network.STA_IF)
if not sta.isconnected():
    raise OSError("Connect Wi-Fi first")

BROKER = ""  # LAN broker host or IP, without a URL prefix.
TOPIC = "lab/desk01/light"
if not BROKER:
    raise ValueError("Set BROKER and choose a unique TOPIC")

client = MqttClient()
client.connect(BROKER, port=1883)
try:
    light.init()
    try:
        for seq in range(10):
            data = json.dumps({"seq": seq, "lux": light.read()})
            client.publish(TOPIC, data)
            print(data)
            time.sleep_ms(1000)
    finally:
        light.deinit()
finally:
    client.disconnect()
