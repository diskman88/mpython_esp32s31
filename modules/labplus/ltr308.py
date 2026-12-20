# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""LTR-308ALS ambient light sensor."""
import time


class LTR308:
    _GAINS = (1, 3, 6, 9, 18)

    def __init__(self, i2c, gain=1, address=0x53):
        if type(gain) is not int or not 0 <= gain < len(self._GAINS):
            raise ValueError("invalid light gain")
        self._bus = i2c
        self._addr = address
        self.gain = gain
        if i2c.readfrom_mem(address, 6, 1)[0] != 0xb1:
            raise OSError("LTR308 ID mismatch")
        i2c.writeto_mem(address, 4, b"\x22")
        i2c.writeto_mem(address, 5, bytes((gain,)))
        i2c.writeto_mem(address, 0, b"\x02")
        time.sleep_ms(120)

    def read(self):
        """Return estimated lux and raw ADC count."""
        data = self._bus.readfrom_mem(self._addr, 0x0d, 3)
        raw = int.from_bytes(data, "little") & 0xfffff
        return raw * 0.6 / self._GAINS[self.gain], raw

    def deinit(self):
        self._bus.writeto_mem(self._addr, 0, b"\x00")
