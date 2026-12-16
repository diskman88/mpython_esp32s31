# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Binary UART packets for external K210, K230 and V831 cameras."""
class CameraUART:
    def __init__(self, uart, model):
        if model not in ("K210", "K230", "V831"):
            raise ValueError("unknown camera")
        self.uart = uart
        self._tx = b"\xaa" if model == "V831" else b"\xaa\xbb"
        self._rx = b"\xbb" if model == "V831" else b"\xbb\xaa"
        self._length = 9 if model == "V831" else 12
        self._buffer = b""

    def send(self, cmd, cmd_type, cmd_data=b""):
        data = bytes(cmd_data)
        if len(data) > 8:
            raise ValueError("expected up to eight data bytes")
        packet = self._tx + bytes((1, cmd, cmd_type)) + data + bytes(8 - len(data))
        packet += bytes((sum(packet) & 255,))
        if self.uart.write(packet) != len(packet):
            raise OSError("short camera write")

    def receive(self):
        """Return (command, subtype, raw payload) or None for an incomplete packet."""
        buf = self._buffer
        header = self._rx + b"\x01"
        if len(buf) < self._length:
            available = self.uart.any()
            if available:
                buf += self.uart.read(min(available, 96)) or b""
        while len(buf) >= self._length:
            if buf[:len(header)] != header:
                buf = buf[1:]
                continue
            packet = buf[:self._length]
            if sum(packet[:-1]) & 255 != packet[-1]:
                self._buffer = buf[1:]
                raise ValueError("camera checksum")
            self._buffer = buf[self._length:]
            start = len(header)
            return packet[start], packet[start + 1], bytes(packet[start + 2:-1])
        self._buffer = buf
        return None
