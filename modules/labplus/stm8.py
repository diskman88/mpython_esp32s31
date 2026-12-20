# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""STM8 motor and power controller using the Labplus shield protocol."""

_active = []


def _stop_all():
    # Called on VM reset before the I2C instances are released.
    error = None
    for i in range(len(_active) - 1, -1, -1):
        try:
            _active[i].deinit()
        except OSError as exc:
            error = exc
    if error is not None:
        raise error


class STM8:
    def __init__(self, i2c, address=0x11):
        self._bus = i2c
        self._addr = address
        self._running = 0

    def _send(self, data):
        if self._bus.writeto(self._addr, data) != len(data):
            raise OSError("incomplete STM8 command")

    def battery_mv(self):
        """Read millivolts. The command must end with STOP before the read."""
        self._send(b"\x03")
        return int.from_bytes(self._bus.readfrom(self._addr, 2), "little")

    def set_motor(self, motor, speed):
        """Set motor 1 or 2 to -100..100. Zero stops the motor."""
        if type(motor) is not int or motor not in (1, 2):
            raise ValueError("invalid motor")
        if type(speed) is not int or not -100 <= speed <= 100:
            raise ValueError("invalid speed")
        # A failed transfer may still have reached the controller.
        if speed:
            if not self._running:
                _active.append(self)
            self._running |= 1 << motor
        self._send(bytes((motor, speed & 255)))
        if not speed and self._running:
            self._running &= ~(1 << motor)
            if not self._running:
                _active.remove(self)

    def power_off(self):
        self._send(b"\x06\x01")

    def deinit(self):
        error = None
        for motor in (1, 2):
            if self._running & (1 << motor):
                try:
                    self.set_motor(motor, 0)
                except OSError as exc:
                    error = exc
        if error is not None:
            raise error
