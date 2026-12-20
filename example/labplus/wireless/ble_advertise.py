# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import bluetooth
import time

ble = bluetooth.BLE()
if ble.active():
    raise OSError("BLE already active")
name = b"Labplus-S31"
payload = b"\x02\x01\x06" + bytes((len(name) + 1, 9)) + name
ble.active(True)
try:
    ble.gap_advertise(200000, adv_data=payload, connectable=False)
    print("Advertising", name)
    time.sleep(20)
finally:
    ble.active(False)
