# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import socket

receiver = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
try:
    receiver.bind(("127.0.0.1", 19123))
    receiver.settimeout(2)
    sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sender.sendto(b"ping", ("127.0.0.1", 19123))
        data, peer = receiver.recvfrom(64)
        print(data, peer)
    finally:
        sender.close()
finally:
    receiver.close()
