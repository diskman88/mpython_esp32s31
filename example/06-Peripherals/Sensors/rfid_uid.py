# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: read an MFRC522 card UID; no card data is modified.
from mpython import rfid
import time

try:
    rfid.init()
    print("Hold a card near the reader; stop with Ctrl+C")
    while True:
        uid = rfid.uid()
        if uid is not None:
            print("UID:", uid.hex())
        time.sleep_ms(500)
finally:
    rfid.deinit()
