# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

class EncoderMotor:
    """Labplus I2C encoder controller at 0x12. Construction never starts a motor."""

    def __init__(self, i2c):
        self.bus = i2c

    def stop(self):
        self.bus.writeto(0x12, b"\x01")

    def move(self, left, right):
        """Set signed left and right speed percentages."""
        for speed in (left, right):
            if type(speed) is not int or not -100 <= speed <= 100:
                raise ValueError("speed must be -100..100")
        self.bus.writeto(0x12, bytes([2, left & 255, right & 255]))

    def _target(self, command, speed, target):
        if type(speed) is not int or not 0 <= speed <= 100:
            raise ValueError("speed must be 0..100")
        if type(target) is not int or not 0 <= target <= 65535:
            raise ValueError("invalid target")
        self.bus.writeto(0x12, bytes([command, speed, target & 255, target >> 8]))

    def turn_angle(self, direction, speed, angle):
        """Direction 3 turns left and 4 turns right, angle in degrees."""
        if direction not in (3, 4) or not 0 <= angle <= 360:
            raise ValueError("invalid turn")
        self._target(direction, speed, angle)

    def move_distance(self, speed, distance):
        """Send a target in controller units. Calibrate against the wheel setup."""
        self._target(5, speed, distance)
