# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""QMI8658 six-axis IMU on a caller-owned I2C bus."""
import struct
import time


class QMI8658:
    def __init__(self, i2c, address=0x6b):
        if address not in (0x6a, 0x6b):
            raise ValueError("invalid QMI8658 address")
        self._bus = i2c
        self._addr = address
        if i2c.readfrom_mem(address, 0, 1)[0] != 5:
            raise OSError("QMI8658 ID mismatch")
        self._write(8, 0)
        self._write(2, 0x60)  # Auto-increment and coherent bursts
        self._write(3, 0x23)  # +/-8 g
        self._write(4, 0x53)  # +/-512 deg/s
        self._write(8, 3)
        self._accel = 4096
        self._gyro = 64
        self._settling = True

    def _write(self, reg, value):
        self._bus.writeto_mem(self._addr, reg, bytes((value,)))

    def configure(self, gyro, is_range, value):
        if is_range:
            valid = range(8 if gyro else 4)
        else:
            valid = range(9) if gyro else (0, 1, 2, 3, 4, 5, 6, 7, 8, 12, 13, 14, 15)
        if type(value) is not int or value not in valid:
            raise ValueError("invalid QMI8658 range or rate")
        reg = 4 if gyro else 3
        old = self._bus.readfrom_mem(self._addr, reg, 1)[0]
        new = ((old & 0x8f) | (value << 4)) if is_range else ((old & 0xf0) | value)
        if new == old:
            return
        # Stop both engines before changing CTRL2/3. Reading immediately with
        # the new scale can report a saturated sample from the previous range.
        self._write(8, 0)
        try:
            self._write(reg, new)
            if is_range:
                if gyro:
                    self._gyro = 2048 >> value
                else:
                    self._accel = 16384 >> value
        finally:
            self._settling = True
            self._write(8, 3)

    def get_fw_version(self):
        """Request the three version bytes using the CTRL9 command register."""
        self._write(0x0a, 0x10)
        try:
            for _ in range(500):
                if self._bus.readfrom_mem(self._addr, 0x2d, 1)[0] & 0x80:
                    return self._bus.readfrom_mem(self._addr, 0x49, 3)
                time.sleep_ms(2)
            raise OSError("QMI8658 command timed out")
        finally:
            self._write(0x0a, 0)

    def read(self):
        """Return ax, ay, az (m/s²), gx, gy, gz (deg/s) and temperature (°C)."""
        if self._settling:
            # STATUS0 reports fresh accel and gyro data. Registers can still
            # contain zeros or a sample from a previous run after 50 ms.
            for _ in range(240):
                if self._bus.readfrom_mem(self._addr, 0x2e, 1)[0] & 3 == 3:
                    self._settling = False
                    break
                time.sleep_ms(5)
            else:
                raise OSError("QMI8658 startup timeout")
        data = self._bus.readfrom_mem(self._addr, 0x33, 14)
        temp, x, y, z, gx, gy, gz = struct.unpack("<hhhhhhh", data)
        scale = 9.807 / self._accel
        return (x * scale, y * scale, z * scale,
                gx / self._gyro, gy / self._gyro, gz / self._gyro, temp / 256)

    def deinit(self):
        self._write(8, 0)
