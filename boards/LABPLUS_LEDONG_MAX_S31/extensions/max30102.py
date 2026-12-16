# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Raw optical FIFO samples. No medical interpretation."""
import mpython
import time


class MAX30102:
    def __init__(self, i2c=mpython.i2c):
        self.i2c = i2c
        if self._byte(0xff) != 0x15:
            raise OSError("unexpected optical sensor")

    def _byte(self, register):
        return self.i2c.readfrom_mem(0x57, register, 1)[0]

    def _write(self, register, value):
        self.i2c.writeto_mem(0x57, register, bytes([value]))

    def shutdown(self):
        self._write(9, 0x80)

    def reset(self):
        self._write(9, 0x40)
        for _ in range(100):
            if not self._byte(9) & 0x40:
                return
            time.sleep_ms(1)
        raise OSError("sensor reset timeout")

    def setup(self):
        self.reset()
        for register, value in ((4, 0), (5, 0), (6, 0), (8, 0x4f), (10, 0x27),
                                (12, 0x24), (13, 0x24), (9, 3)):
            self._write(register, value)

    def read_fifo(self):
        data = self.i2c.readfrom_mem(0x57, 7, 6)
        if len(data) != 6:
            raise OSError("short FIFO frame")
        return int.from_bytes(data[:3], "big") & 0x3ffff, int.from_bytes(data[3:], "big") & 0x3ffff

    def read_sequential(self, amount=100):
        if not isinstance(amount, int) or not 1 <= amount <= 1024:
            raise ValueError("expected 1-1024 samples")
        red, ir = [], []
        for _ in range(amount):
            start = time.ticks_ms()
            while self._byte(4) == self._byte(6):
                if time.ticks_diff(time.ticks_ms(), start) > 500:
                    raise OSError("FIFO timeout")
                time.sleep_ms(2)
            a, b = self.read_fifo()
            red.append(a)
            ir.append(b)
        return red, ir
