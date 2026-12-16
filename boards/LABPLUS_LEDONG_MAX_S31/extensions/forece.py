# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Labplus force sensor. The module spelling matches the classroom API."""
import time
import struct
import mpython


class Forece:
    def __init__(self, i2c=mpython.i2c):
        self.i2c = i2c

    def read_firmware_version(self):
        return ".".join(str(n) for n in self.i2c.readfrom_mem(0x50, 0x10, 4))

    def read_sensor_data(self):
        bus = self.i2c
        bus.writeto_mem(0x50, 0xf6, b"\x20")
        try:
            bus.writeto_mem(0x50, 0xf7, b"\x00")
            start = time.ticks_ms()
            while True:
                length = bus.readfrom_mem(0x50, 0xf7, 1)[0]
                if length:
                    break
                if time.ticks_diff(time.ticks_ms(), start) >= 100:
                    raise OSError("force sensor timeout")
                time.sleep_ms(1)
            if length < 4 or length % 2:
                raise ValueError("invalid force frame")
            raw = bus.readfrom_mem(0x50, 0xf8, length)
            words = struct.unpack("<%dh" % (length // 2), raw)
            if sum(words) != 0:
                raise ValueError("force checksum")
            return [words[0]]
        finally:
            bus.writeto_mem(0x50, 0xf6, b"\x00")

    def read(self):
        grams = min(2000, max(0, self.read_sensor_data()[0]))
        return grams * 0.00981, grams
