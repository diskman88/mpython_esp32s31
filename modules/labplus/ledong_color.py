# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import time
import struct


class Color:
    def __init__(self, i2c):
        self.i2c = i2c

    def read(self):
        """Return an RGB tuple scaled together to 0..255, or None if not ready."""
        bus = self.i2c
        bus.writeto(10, b"\x01")
        time.sleep_ms(100)
        bus.writeto(10, b"\x02")
        if bus.readfrom(10, 1) != b"\x03":
            return None
        bus.writeto(10, b"\x03")
        g, b, r = struct.unpack("<HHH", bus.readfrom(10, 6))
        scale = max(255, r, g, b)
        return tuple(x * 255 // scale for x in (r, g, b))
