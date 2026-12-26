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

# Choose a free ADC-capable native GPIO after checking the connector and voltage.
GPIO = None
if GPIO is None:
    raise ValueError("Set GPIO to a verified ADC pin")
sensor = machine.ADC(machine.Pin(GPIO))
client = MQTTClient(identity, HOST, port=PORT, user=USER.encode(),
                    password=PASSWORD.encode(), keepalive=60)
try:
    client.connect(timeout=8)
    for i in range(5):
        value = sensor.read_u16()
        client.publish(topic, str(value).encode())
        print("ADC", value)
        time.sleep(2)
finally:
    try:
        if client.sock is not None:
            try:
                client.disconnect()
            except OSError:
                client.sock.close()
    finally:
        if hasattr(sensor, "deinit"):
            sensor.deinit()
