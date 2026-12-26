# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import machine
import network
import time
from umqtt.simple import MQTTClient

# Plain MQTT for classroom test data. Set device credentials locally, never the web login.
HOST = "iot.mpython.cn"
PORT = 1883
USER = ""
PASSWORD = ""
TOPIC = ""
CLIENT_ID = ""  # Use the assigned ID if required, otherwise use the board ID.

if not (USER and PASSWORD and TOPIC) or "+" in TOPIC or "#" in TOPIC:
    raise ValueError("Set device credentials and one exact project topic")
sta = network.WLAN(network.STA_IF)
if not sta.isconnected():
    raise OSError("Connect Wi-Fi first")
topic = TOPIC.encode()
identity = (CLIENT_ID or machine.unique_id().hex()).encode()

probe = b"hello-" + identity + b"-" + str(time.ticks_ms()).encode()
received = False


def on_message(key, payload):
    global received
    if key == topic and payload == probe:
        received = True


client = MQTTClient(identity, HOST, port=PORT, user=USER.encode(),
                    password=PASSWORD.encode(), keepalive=60)
client.set_callback(on_message)
try:
    client.connect(timeout=8)
    client.subscribe(topic)
    client.publish(topic, probe)
    start = time.ticks_ms()
    while not received and time.ticks_diff(time.ticks_ms(), start) < 5000:
        client.check_msg()
        time.sleep_ms(25)
    if not received:
        raise OSError("No echo. Check permissions, topic and self-delivery policy")
    print("MQTT echo OK")
finally:
    if client.sock is not None:
        try:
            client.disconnect()
        except OSError:
            client.sock.close()
