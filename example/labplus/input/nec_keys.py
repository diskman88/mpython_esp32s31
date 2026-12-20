# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import time
from ir_remote import IRReceiver

remote = IRReceiver(42)
start = time.ticks_ms()
while time.ticks_diff(time.ticks_ms(), start) < 15000:
    try:
        ok, _, repeats, stamp, key = remote.scan()
        if ok:
            print(stamp, key, repeats)
    except ValueError as error:
        print(error)
