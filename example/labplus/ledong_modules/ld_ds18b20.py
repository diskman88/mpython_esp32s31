# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""DS18B20 温度 · 接线实验。先 import onewire, machine，然后传入 onewire.OneWire(machine.Pin(gpio))。核实上拉。1-Wire 总线，需核对上拉与供电。"""

import time
import ds18x20


def run(one_wire):
    sensor = ds18x20.DS18X20(one_wire)
    roms = sensor.scan()
    if not roms:
        return []
    sensor.convert_temp()
    time.sleep_ms(750)
    return [sensor.read_temp(rom) for rom in roms]
