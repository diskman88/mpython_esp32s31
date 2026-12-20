# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

from machine import SoftI2C, Pin
from sht20 import SHT20

bus = SoftI2C(scl=Pin(42), sda=Pin(43), freq=100000)
if 0x40 not in bus.scan():
    raise OSError("SHT20 not found")
sensor = SHT20(bus)
print(sensor.temperature(), sensor.humidity())
