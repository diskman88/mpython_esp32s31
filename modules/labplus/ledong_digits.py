# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

class Digits:
    """Four digits. Select the chip explicitly before writing to the bus."""

    def __init__(self, i2c, chip):
        if chip not in ("TM1650", "HT16K33"):
            raise ValueError("unknown display chip")
        self.bus = i2c
        self.chip = chip

    def show(self, value):
        """Show an integer from 0 to 9999, blanking leading zeros."""
        if type(value) is not int or not 0 <= value <= 9999:
            raise ValueError("expected 0..9999")
        digits = ("%4d" % value)
        if self.chip == "TM1650":
            codes = (63, 6, 91, 79, 102, 109, 125, 7, 127, 111)
            self.bus.writeto(0x24, b"\x01")
            for i, d in enumerate(digits):
                self.bus.writeto(0x34 + i, bytes([0 if d == " " else codes[int(d)]]))
        else:
            codes = (252, 96, 218, 242, 102, 182, 190, 224, 254, 246)
            data = bytearray(17)
            for i, d in enumerate(digits):
                if d != " ":
                    data[1 + 2 * i] = codes[int(d)]
            for command in (b"\x21", b"\x81", b"\xe7", data):
                self.bus.writeto(0x70, command)
