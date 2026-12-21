# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""MMC5603 magnetic field sensor."""
import time


class MMC5603:
    def __init__(self, i2c, address=0x30):
        self._bus = i2c
        self._addr = address
        if i2c.readfrom_mem(address, 0x39, 1)[0] != 0x10:
            raise OSError("MMC5603 ID mismatch")
        # A pending data-ready flag survives until a data register is read.
        # Discard it so the first conversion cannot return stale power-up data.
        if i2c.readfrom_mem(address, 0x18, 1)[0] & 0x40:
            i2c.readfrom_mem(address, 0, 1)
        i2c.writeto_mem(address, 0x1b, b"\x20")

    def read(self):
        """Trigger one conversion and return three axes in µT."""
        self._bus.writeto_mem(self._addr, 0x1b, b"\x21")
        for _ in range(30):
            if self._bus.readfrom_mem(self._addr, 0x18, 1)[0] & 0x40:
                break
            time.sleep_ms(2)
        else:
            raise OSError("MMC5603 conversion timeout")
        d = self._bus.readfrom_mem(self._addr, 0, 9)
        return tuple(((d[2*i] << 12 | d[2*i+1] << 4 | d[6+i] >> 4) - 524288)
                     * 0.00625 for i in range(3))

    def deinit(self):
        self._bus.writeto_mem(self._addr, 0x1b, b"\x00")
