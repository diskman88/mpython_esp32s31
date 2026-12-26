# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

class DC01:
    """UART PM2.5 module. Only report new samples with a valid checksum."""

    def __init__(self, uart):
        self.uart = uart
        self._buffer = b""

    def read(self):
        """Return micrograms per cubic metre or None for incomplete/invalid data."""
        if self.uart.any():
            self._buffer += self.uart.read(128) or b""
        latest = None
        data = self._buffer
        i = 0
        while i + 4 <= len(data):
            if data[i] == 0xa5:
                hi, lo, check = data[i + 1:i + 4]
                if (((0xa5 + hi + lo) ^ 0x80) & 255) == check:
                    latest = ((hi << 7) | (lo & 127)) * 0.4
                    i += 4
                    continue
            i += 1
        self._buffer = data[i:]
        return latest
