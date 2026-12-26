# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import time


class MP3:
    """WT2003H4-16S player on a 9600 baud 8N2 UART."""

    def __init__(self, uart):
        self.uart = uart

    def _send(self, *payload):
        body = bytes([len(payload) + 2]) + bytes(payload)
        frame = b"\x7e" + body + bytes([sum(body) & 255, 0xef])
        if self.uart.write(frame) != len(frame):
            raise OSError("incomplete MP3 command")
        time.sleep_ms(100)

    def volume(self, percent):
        if type(percent) is not int or not 0 <= percent <= 100:
            raise ValueError("volume must be 0..100")
        self._send(0xae, percent * 30 // 100)

    def play(self, track):
        """Start the specified local track using the speaker output."""
        if type(track) is not int or not 1 <= track <= 65535:
            raise ValueError("invalid track")
        self._send(0xb6, 1)
        self._send(0xa2, track >> 8, track & 255)

    def toggle_pause(self):
        self._send(0xaa)

    def stop(self):
        self._send(0xab)
