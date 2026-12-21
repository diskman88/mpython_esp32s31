# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""SC7U22 six-axis motion sensor on a caller-owned I2C bus."""
import struct
import time


class SC7U22:
    def __init__(self, i2c, address=0x18):
        if i2c.readfrom_mem(address, 0x01, 1)[0] != 0x6a:
            raise OSError("SC7U22 ID mismatch")
        self._bus = i2c
        self._address = address
        # Z20 parts can power up with address increment disabled. Latch each
        # axis until both bytes are read and advance through the 12-byte burst.
        config = i2c.readfrom_mem(address, 0x04, 1)[0]
        i2c.writeto_mem(address, 0x04, bytes((config | 0x50,)))
        # Configure ±4 g and ±250 degrees/s before enabling both engines.
        i2c.writeto_mem(address, 0x41, b"\x01")
        i2c.writeto_mem(address, 0x40, b"\xa9")
        i2c.writeto_mem(address, 0x43, b"\x03")
        i2c.writeto_mem(address, 0x42, b"\xa8")
        i2c.writeto_mem(address, 0x7d, b"\x06")
        self._settling = True

    def read(self):
        """Return ax, ay, az (m/s²) and gx, gy, gz (degrees/s)."""
        if self._bus is None:
            raise OSError("SC7U22 is closed")
        if self._settling:
            time.sleep_ms(250)
            self._settling = False
        data = self._bus.readfrom_mem(self._address, 0x0c, 12)
        ax, ay, az, gx, gy, gz = struct.unpack(">hhhhhh", data)
        scale = 9.807 / 8192
        return (ax * scale, ay * scale, az * scale,
                gx / 131.072, gy / 131.072, gz / 131.072)

    def deinit(self):
        if self._bus is not None:
            self._bus.writeto_mem(self._address, 0x7d, b"\x00")
            self._bus = None
