# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import network
import espnow
import binascii

TARGET = ""
if len(TARGET) != 12:
    raise ValueError("Set the 12 hex digits of the receiver STA MAC")
peer = binascii.unhexlify(TARGET)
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
    radio.add_peer(peer)
    print("link ACK", radio.send(peer, b"hello from S31"))
finally:
    try:
        radio.active(False)
    finally:
        if not was_active:
            sta.active(False)
