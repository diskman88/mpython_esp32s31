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

# None prints only. To test a separate active-high LED, set its verified output GPIO.
LED_GPIO = None
led = None if LED_GPIO is None else machine.Pin(LED_GPIO, machine.Pin.OUT, value=0)


def on_message(key, payload):
    if key != topic:
        return
    print("Received", payload)
    if led is not None and payload in (b"0", b"1"):
        led.value(int(payload))


failures = 0
while True:
    client = MQTTClient(identity, HOST, port=PORT, user=USER.encode(),
                        password=PASSWORD.encode(), keepalive=60)
    client.set_callback(on_message)
    try:
        if not sta.isconnected():
            raise OSError("Wi-Fi unavailable")
        client.connect(timeout=8)
        client.subscribe(topic)
        print("Subscribed")
        last_ping = time.ticks_ms()
        while True:
            client.check_msg()
            if time.ticks_diff(time.ticks_ms(), last_ping) >= 25000:
                client.ping()
                last_ping = time.ticks_ms()
                failures = 0
            time.sleep_ms(50)
    except OSError:
        failures += 1
        if failures > 3:
            raise
    finally:
        if led is not None:
            led.value(0)
        if client.sock is not None:
            client.sock.close()
    time.sleep(2 ** failures)
