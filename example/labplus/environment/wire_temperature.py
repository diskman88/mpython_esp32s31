# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import time
from machine import Pin
from onewire import OneWire
from ds18x20 import DS18X20

thermometers = DS18X20(OneWire(Pin(42)))
roms = thermometers.scan()
if not roms:
    raise OSError("No DS18B20 found")
thermometers.convert_temp()
time.sleep_ms(750)
for rom in roms:
    print(rom, thermometers.read_temp(rom), "C")
