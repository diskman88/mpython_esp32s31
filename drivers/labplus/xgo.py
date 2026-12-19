# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Read-only XGO telemetry on a dedicated UART."""


class XGO:
    def __init__(self, uart):
        self.uart = uart

    def _read(self, address, length):
        request = bytes((9, 2, address, length))
        frame = b"\x55\x00" + request + bytes((255 - (sum(request) & 255), 0, 0xaa))
        if self.uart.write(frame) != len(frame):
            raise OSError("short XGO write")
        reply = self.uart.read(8 + length)
        if not reply or len(reply) != 8 + length:
            raise OSError("incomplete XGO response")
        if (reply[:2] != b"\x55\x00" or reply[2] != len(reply) or reply[4] != address
                or reply[-2:] != b"\x00\xaa" or sum(reply[2:-2]) & 255 != 255):
            raise ValueError("invalid XGO response")
        return reply[5:-3]

    def read_battery(self):
        return self._read(1, 1)[0]

    def read_firmware(self):
        return self._read(7, 10).rstrip(b"\x00").decode()
