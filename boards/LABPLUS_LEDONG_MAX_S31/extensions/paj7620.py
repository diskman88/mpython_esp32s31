# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""PAJ7620 register access for modules with a vendor-supplied initialization profile."""
import mpython
import time


class PAJ7620:
    def __init__(self, i2c=mpython.i2c, *, profile=None):
        self.i2c = i2c
        self.paj7620SelectBank(0)
        if self.paj7620ReadReg(0, 1)[0] != 0x20:
            raise OSError("unexpected PAJ7620 ID")
        if profile is not None:
            try:
                for register, value in profile:
                    self.paj7620WriteReg(register, value)
            finally:
                self.paj7620SelectBank(0)

    def paj7620WriteReg(self, addr, cmd):
        self.i2c.writeto_mem(0x73, addr, bytes([cmd]))

    def paj7620ReadReg(self, addr, qty):
        return self.i2c.readfrom_mem(0x73, addr, qty)

    def paj7620SelectBank(self, bank):
        if bank not in (0, 1):
            raise ValueError("invalid bank")
        self.paj7620WriteReg(0xef, bank)

    def return_gesture(self):
        code = self.paj7620ReadReg(0x43, 1)[0]
        if code in (1, 2, 4, 8):
            time.sleep_ms(500)
            follow = self.paj7620ReadReg(0x43, 1)[0]
            if follow in (16, 32):
                code = follow
        if not code:
            return 9 if self.paj7620ReadReg(0x44, 1)[0] & 1 else 0
        return {16: 1, 32: 2, 1: 3, 2: 4, 4: 5, 8: 6, 64: 7, 128: 8}.get(code, 0)
