# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Labplus weather station Modbus RTU reads over a user-owned UART."""
import struct


def _crc(data):
    value = 0xffff
    for octet in data:
        value ^= octet
        for _ in range(8):
            value = (value >> 1) ^ (0xa001 if value & 1 else 0)
    return struct.pack("<H", value)


class WEATHER:
    def __init__(self, uart):
        self.uart = uart

    def _registers(self, station, address, count):
        request = struct.pack(">BBHH", station, 3, address, count)
        if self.uart.write(request + _crc(request)) != 8:
            raise OSError("short Modbus write")
        packet = self.uart.read(5 + count * 2)
        if not packet or len(packet) != 5 + count * 2:
            raise OSError("incomplete Modbus response")
        if packet[:3] != bytes((station, 3, count * 2)) or _crc(packet[:-2]) != packet[-2:]:
            raise ValueError("invalid Modbus response")
        return struct.unpack(">%dH" % count, packet[3:-2])

    def read_rainfall(self):
        return self._registers(10, 0, 1)[0] / 10

    def read_wind_power(self):
        speed, level = self._registers(2, 0, 2)
        return speed / 10, level

    def read_wind_direction(self):
        return self._registers(1, 0, 2)

    def read_T_H_P(self):
        values = self._registers(3, 500, 6)
        return values[0], values[1], values[5]
