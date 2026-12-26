# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Two DC motors on the Labplus micro:bit / Z20 edge-connector shield."""

M1 = 1
M2 = 2
_ADDRESS = 0x11


def _write(data):
    # Resolve the board bus only on the actual commands. Never own it.
    try:
        from microbit import i2c
    except ImportError:
        import os
        if os.uname().machine.split()[0] not in ("LABPLUS_Z20", "LABPLUS_MPYTHON_V3_S3"):
            raise RuntimeError("expected Z20, mPython V3 or micro:bit")
        from mpython import i2c
        if i2c().writeto(_ADDRESS, data) != len(data):
            raise OSError("incomplete motor command")
    else:
        i2c.write(_ADDRESS, data)


class _Motor:
    def __init__(self):
        self._active = 0

    def set_speed(self, number, speed):
        """Set M1 or M2 to an integer from -100 to 100. Zero stops it."""
        if type(number) is not int or number not in (M1, M2):
            raise ValueError("expected motor 1 or 2")
        if type(speed) is not int or not -100 <= speed <= 100:
            raise ValueError("expected speed -100..100")
        bit = 1 << number
        if speed:
            # Even a failed transfer may have reached the motor controller.
            self._active |= bit
        _write(bytes((number, speed & 0xff)))
        if not speed:
            self._active &= ~bit

    def stop(self, number=None):
        """Stop one motor, or explicitly stop both even after a VM restart."""
        if number is not None:
            self.set_speed(number, 0)
        else:
            self._stop_mask((1 << M1) | (1 << M2))

    def _stop_mask(self, mask):
        error = None
        for number in (M1, M2):
            if mask & (1 << number):
                try:
                    self.set_speed(number, 0)
                except OSError as exc:
                    error = exc
        if error is not None:
            raise error


motor = _Motor()


def deinit():
    """Stop channels started by this module without releasing the shared I2C bus."""
    motor._stop_mask(motor._active)
