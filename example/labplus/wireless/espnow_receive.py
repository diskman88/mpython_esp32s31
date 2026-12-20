# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import network
import espnow
import binascii

sta = network.WLAN(network.STA_IF)
was_active = sta.active()
radio = espnow.ESPNow()
if radio.active():
    raise OSError("ESP-NOW already active")
try:
    sta.active(True)
    print("STA MAC", binascii.hexlify(sta.config("mac")).decode())
    print("channel", sta.config("channel"))
    radio.active(True)
    peer, payload = radio.recv(20000)
    print(payload if peer is not None else "No packet")
finally:
    try:
        radio.active(False)
    finally:
        if not was_active:
            sta.active(False)
