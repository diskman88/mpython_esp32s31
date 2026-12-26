# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

class SpeechSynthesis:
    def __init__(self, uart):
        self.uart = uart

    def play(self, text):
        """Send ASCII str or pre-encoded GB2312 bytes. Wait for playback before sending more."""
        if isinstance(text, str):
            if any(ord(c) > 127 for c in text):
                raise ValueError("encode Chinese as GB2312 bytes on the host")
            text = text.encode()
        if not isinstance(text, (bytes, bytearray)) or not 1 <= len(text) <= 65533:
            raise ValueError("invalid speech data")
        length = len(text) + 2
        frame = bytes([0xfd, length >> 8, length & 255, 1, 0]) + bytes(text)
        if self.uart.write(frame) != len(frame):
            raise OSError("incomplete speech command")
