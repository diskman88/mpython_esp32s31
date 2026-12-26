# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

class ASRPRO:
    """Read decimal command IDs from an existing UART with an inter-byte timeout."""

    def __init__(self, uart):
        self.uart = uart

    def read(self):
        """One ASCII ID per line or idle-delimited burst. None means no result."""
        if not self.uart.any():
            return None
        data = self.uart.readline()
        if not data:
            return None
        data = data.strip()
        if not data or len(data) > 9 or any(c < 48 or c > 57 for c in data):
            return None
        return int(data)
