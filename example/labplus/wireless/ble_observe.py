# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import bluetooth
import time

ble = bluetooth.BLE()
if ble.active():
    raise OSError("BLE already active")
result = [0, None]


def on_event(event, data):
    if event == 5:  # _IRQ_SCAN_RESULT
        _, _, _, rssi, payload = data
        if b"Labplus-S31" in bytes(payload):
            result[0] += 1
            result[1] = rssi


ble.active(True)
try:
    ble.irq(on_event)
    ble.gap_scan(5000, 30000, 30000)
    time.sleep_ms(5300)
    print("reports / RSSI", result)
finally:
    ble.irq(None)
    ble.active(False)
