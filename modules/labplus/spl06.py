# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""SPL06 barometer with factory temperature and pressure compensation."""
import struct
import time


def _signed(x, bits):
    sign = 1 << (bits - 1)
    return (x ^ sign) - sign


class SPL06:
    def __init__(self, i2c, address=0x76):
        if address not in (0x76, 0x77):
            raise ValueError("invalid SPL06 address")
        self._bus = i2c
        self._addr = address
        if i2c.readfrom_mem(address, 0x0d, 1)[0] != 0x10:
            raise OSError("SPL06 ID mismatch")
        for _ in range(20):
            if i2c.readfrom_mem(address, 8, 1)[0] & 0xc0 == 0xc0:
                break
            time.sleep_ms(10)
        else:
            raise OSError("SPL06 calibration timeout")
        d = i2c.readfrom_mem(address, 0x10, 18)
        self._c = (
            _signed(d[0] << 4 | d[1] >> 4, 12),
            _signed((d[1] & 15) << 8 | d[2], 12),
            _signed(d[3] << 12 | d[4] << 4 | d[5] >> 4, 20),
            _signed((d[5] & 15) << 16 | d[6] << 8 | d[7], 20),
        ) + struct.unpack(">hhhhh", d[8:])
        self.deinit()
        i2c.writeto_mem(address, 6, b"\x24")  # 4 Hz, pressure x16
        i2c.writeto_mem(address, 7, b"\xa1")  # 4 Hz, external temperature x2
        i2c.writeto_mem(address, 9, b"\x04")  # Shift pressure for x16
        i2c.writeto_mem(address, 8, b"\x07")
        time.sleep_ms(260)

    def read(self):
        """Return temperature in °C and pressure in Pa."""
        d = self._bus.readfrom_mem(self._addr, 0, 6)
        p = _signed(int.from_bytes(d[:3], "big"), 24) / 253952
        t = _signed(int.from_bytes(d[3:], "big"), 24) / 1572864
        c0, c1, c00, c10, c01, c11, c20, c21, c30 = self._c
        pressure = c00 + p * (c10 + p * (c20 + p * c30)) + t * (c01 + p * (c11 + p * c21))
        return c0 * 0.5 + c1 * t, pressure

    def deinit(self):
        self._bus.writeto_mem(self._addr, 8, b"\x00")
