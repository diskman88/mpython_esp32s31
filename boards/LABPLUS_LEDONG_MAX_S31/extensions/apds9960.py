# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""APDS9960 ambient light, colour, proximity and directional gesture FIFO."""
import mpython
import time


class Gesture:
    def __init__(self, i2c=mpython.i2c, address=0x39):
        self.bus = i2c
        self.address = address
        if self._read(0x92) not in (0xab, 0x9c, 0xa8):
            raise OSError("unexpected APDS9960 ID")

    def _read(self, reg, n=1):
        return int.from_bytes(self.bus.readfrom_mem(self.address, reg, n), "little")

    def _write(self, reg, value):
        self.bus.writeto_mem(self.address, reg, bytes([value]))

    def enableLightSensor(self):
        self._write(0x81, 219)
        self._write(0x80, self._read(0x80) | 3)

    def enableProximitySensor(self):
        self._write(0x8e, 0x87)
        self._write(0x80, self._read(0x80) | 5)

    def disablePower(self):
        self._write(0x80, 0)

    def readAmbientLight(self):
        return self._read(0x94, 2)

    def readRedLight(self):
        return self._read(0x96, 2)

    def readGreenLight(self):
        return self._read(0x98, 2)

    def readBlueLight(self):
        return self._read(0x9a, 2)

    def readProximity(self):
        return self._read(0x9c)

    def enableGestureSensor(self):
        for reg, val in ((0x83, 255), (0x8e, 0x89), (0xa0, 40), (0xa1, 30),
                         (0xa2, 0x40), (0xa3, 0x41), (0xa6, 0xc9), (0xab, 1)):
            self._write(reg, val)
        self._write(0x80, self._read(0x80) | 0x4d)

    def isGestureAvailable(self):
        return bool(self._read(0xaf) & 1)

    def readGesture(self):
        first = last = None
        start = time.ticks_ms()
        while self.isGestureAvailable():
            if time.ticks_diff(time.ticks_ms(), start) > 1000:
                raise OSError("gesture timeout")
            n = self._read(0xae)
            if n > 32:
                raise OSError("invalid gesture FIFO")
            if n:
                raw = self.bus.readfrom_mem(self.address, 0xfc, n * 4)
                for i in range(0, n * 4, 4):
                    u, d, l, r = raw[i:i + 4]
                    if min(u, d, l, r) > 10:
                        last = ((u - d) / (u + d), (l - r) / (l + r))
                        if first is None:
                            first = last
            time.sleep_ms(10)
        if first is None:
            return 0
        dy, dx = last[0] - first[0], last[1] - first[1]
        if max(abs(dx), abs(dy)) < 0.5:
            return 0
        if abs(dx) > abs(dy):
            return 1 if dx < 0 else 2
        return 3 if dy < 0 else 4
