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
        self._accel_scale = 9.807 / 8192
        self._discard = False
        self._gyro_scale = 250 / 32768
        self._settling = True

    def set_range(self, gyro, full_scale):
        """Select full scale in g or degrees/s without changing the shared bus."""
        if self._bus is None:
            raise OSError("SC7U22 is closed")
        ranges = (2000, 1000, 500, 250, 125) if gyro else (2, 4, 8, 16)
        if full_scale not in ranges:
            raise ValueError("unsupported SC7U22 range")
        reg = 0x43 if gyro else 0x41
        code = ranges.index(full_scale)
        # The selected range latches when the measurement engines start.
        self._bus.writeto_mem(self._address, 0x7d, b"\x00")
        try:
            time.sleep_ms(20)
            self._bus.writeto_mem(self._address, reg, bytes((code,)))
            self._bus.writeto_mem(self._address, 0x7d, b"\x06")
        except OSError:
            # A partial write leaves the conversion factor unknown.
            self._bus = None
            raise
        self._discard = True
        if gyro:
            self._gyro_scale = full_scale / 32768
        else:
            self._accel_scale = 9.807 * full_scale / 32768
        self._settling = True

    def read(self):
        """Return ax, ay, az (m/s²) and gx, gy, gz (degrees/s)."""
        if self._bus is None:
            raise OSError("SC7U22 is closed")
        if self._settling:
            time.sleep_ms(250)
            if self._discard:
                # Clear the latched sample from before the range change.
                self._bus.readfrom_mem(self._address, 0x0c, 12)
                time.sleep_ms(30)
                self._discard = False
            self._settling = False
        data = self._bus.readfrom_mem(self._address, 0x0c, 12)
        ax, ay, az, gx, gy, gz = struct.unpack(">hhhhhh", data)
        scale = self._accel_scale
        rate = self._gyro_scale
        return (ax * scale, ay * scale, az * scale,
                gx * rate, gy * rate, gz * rate)

    def deinit(self):
        if self._bus is not None:
            self._bus.writeto_mem(self._address, 0x7d, b"\x00")
            self._bus = None
