# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max example. Use a free hardware bus and pins for your board.
# P0 = GPIO42 (SCL), P1 = GPIO43 (SDA). The onboard 0x2f is on I2C0.
import machine
import rfid
import time

bus = machine.I2C(1, scl=machine.Pin(42), sda=machine.Pin(43), freq=100000)
reader = rfid.Reader(bus, address=0x2f)
try:
    while True:
        uid = reader.uid()
        if uid is not None:
            print("External UID", uid.hex())
        time.sleep_ms(200)
finally:
    reader.deinit()
