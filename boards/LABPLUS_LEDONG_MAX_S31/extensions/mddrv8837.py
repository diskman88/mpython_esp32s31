# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Explicit initialization of the external four-channel PWM motor board."""
import time


class MDDRV8837:
    _duty = (0x16, 0x17, 0x19, 0x1c, 0x20, 0x21, 0x23, 0x26)

    def __init__(self, i2c, address=0x20, brake_on_stop=True):
        self.i2c = i2c
        self.address = address
        self.brake_on_stop = brake_on_stop
        self._ready = False

    def _write(self, reg, value):
        self.i2c.writeto_mem(self.address, reg, bytes((value,)))

    def begin(self):
        self._ready = False
        self._write(0x7d, 0x12)
        self._write(0x7d, 0x34)
        time.sleep_ms(5)
        if self.i2c.readfrom_mem(self.address, 9, 1) != b"\xff":
            raise OSError("unexpected motor controller")
        for reg in self._duty:
            self._write(reg, 0)
        for reg, value in ((15, 0x40), (16, 0x10), (0, 255), (3, 0), (8, 0), (17, 255), (7, 0)):
            self._write(reg, value)
        self._ready = True
        return True

    def _pair(self, motor, left, right):
        if not self._ready:
            raise OSError("call begin first")
        if motor not in (1, 2, 3, 4):
            raise ValueError("expected motor 1-4")
        a, b = self._duty[2 * motor - 2:2 * motor]
        if left:
            self._write(b, right)
            self._write(a, left)
        else:
            self._write(a, 0)
            self._write(b, right)

    def brake_motor(self, motor):
        self._pair(motor, 255, 255)

    def coast_motor(self, motor):
        self._pair(motor, 0, 0)

    def stop_motor(self, motor):
        if self.brake_on_stop:
            self.brake_motor(motor)
        else:
            self.coast_motor(motor)

    def set_motors(self, m1, m2, m3, m4):
        speeds = (int(m1), int(m2), int(m3), int(m4))
        for motor, speed in enumerate(speeds, 1):
            self.set_motor(motor, speed)

    def set_motor(self, motor, speed, *extra):
        if extra:
            return self.set_motors(motor, speed, *extra)
        speed = min(255, max(-255, int(speed)))
        if speed:
            self._pair(motor, max(0, speed), max(0, -speed))
        else:
            self.stop_motor(motor)
