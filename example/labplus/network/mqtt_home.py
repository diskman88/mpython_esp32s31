# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import time
from mpython import button_a
from smart_home_mqtt import SmartHomeMQTT
import network

sta = network.WLAN(network.STA_IF)
if not sta.isconnected():
    raise OSError("Connect Wi-Fi first")

BROKER = ""
if not BROKER:
    raise ValueError("Set BROKER")
home = SmartHomeMQTT(BROKER, "lab-desk01", None, None, "desk01")
home.register_endpoint("key", "button")
home.connect()
try:
    for _ in range(10):
        home.publish_state("key", {"pressed": button_a.is_pressed()})
        time.sleep_ms(1000)
finally:
    home.disconnect()
