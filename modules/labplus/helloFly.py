# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Encode PyLink telemetry frames. No automatic commands or background tasks."""


def pyLink_pack(fun, buff):
    data = bytes(buff)
    if len(data) > 254:
        raise ValueError("payload too long")
    packet = bytes((0xbb, len(data) + 1, fun)) + data
    return packet + bytes((sum(packet) & 255,))


def unpack(packet):
    if len(packet) < 4 or packet[0] != 0xbb or packet[1] + 3 != len(packet):
        raise ValueError("invalid PyLink frame")
    if sum(packet[:-1]) & 255 != packet[-1]:
        raise ValueError("PyLink checksum")
    return packet[2], packet[3:-1]
