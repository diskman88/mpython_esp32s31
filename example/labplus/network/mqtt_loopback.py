# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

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
    client.subscribe(TOPIC)
    client.publish(TOPIC, "hello")
    start = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), start) < 5000:
        client.mqtt_check_msg()
        if client.message(TOPIC) == "hello":
            print("received: hello")
            break
        time.sleep_ms(20)
    else:
        raise OSError("No MQTT echo")
finally:
    client.disconnect()
