# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import struct


class DelveBit:
    def __init__(self, address, i2c):
        self.address = address
        self.i2c = i2c

    def read_raw(self):
        """Return the two original bytes without assuming scaling or signedness."""
        return self.i2c.readfrom(self.address, 2)

    def common_measure(self):
        return struct.unpack(">h", self.read_raw())[0] / 100
