# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Dual servo and light panel at I2C address 0x12."""
import struct
import mpython


class SolarPanel:
    def __init__(self, i2c=mpython.i2c):
        self.i2c = i2c

    def set_servo(self, servo_num, angle):
        if servo_num == 1:
            value = max(-90, min(90, int(angle) - 90))
        elif servo_num == 2:
            value = max(10, min(90, int(angle)))
        else:
            raise ValueError("expected 1 or 2")
        self.i2c.writeto(0x12, struct.pack("<Bb", servo_num, value))

    def get_light_val(self):
        self.i2c.writeto(0x12, b"\x03")
        return struct.unpack("<4H", self.i2c.readfrom(0x12, 8))
