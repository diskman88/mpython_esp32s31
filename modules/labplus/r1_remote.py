# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""LabPlus R1 17-key NEC remote, address 0xBF00 on P16."""
from ir_remote import IRReceiver

_KEYS = {
    0x00: "1", 0x01: "2", 0x02: "3",
    0x04: "4", 0x05: "5", 0x06: "6",
    0x08: "7", 0x09: "8", 0x0A: "9",
    0x0C: "*", 0x0D: "0", 0x0E: "#",
    0x11: "UP",
    0x14: "LEFT", 0x15: "OK", 0x16: "RIGHT",
    0x19: "DOWN",
}


def key_name(code):
    """Return a key label or None for an unknown command."""
    return _KEYS.get(code)


def key_code(name):
    """Look up a key label such as '1', '*', 'UP' or 'OK'."""
    for code, label in _KEYS.items():
        if name == label:
            return code
    raise ValueError("unknown R1 key")


class Remote:
    def __init__(self):
        """Use one P16 receiver. Z20 buffers edges until read() is polled."""
        try:
            from microbit import pin16
        except ImportError:
            from mpython import PIN_MAP
            self._rx = IRReceiver(PIN_MAP["P16"], extended=True)
            self._rx.start_capture()
        else:
            self._rx = IRReceiver(pin16, extended=True)

    def read(self, repeat=False):
        """Return a key label or None. Pass True to include held-key repeats."""
        try:
            frame = self._rx.scan()
        except ValueError:
            return None
        if not frame[0] or (frame[2] and not repeat) or self._rx.address != 0xBF00:
            return None
        return key_name(frame[4])

    def deinit(self):
        """Release the P16 interrupt on Z20."""
        self._rx.deinit()
