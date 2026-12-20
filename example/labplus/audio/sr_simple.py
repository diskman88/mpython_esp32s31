# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

from audio import sr
import time

sr.init(timeout=6000)
try:
    sr.add(1, "kai deng")
    sr.add(2, "guan deng")
    sr.update()
    sr.trigger_wakeup()
    start = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), start) < 6000:
        command = sr.get_latest_id()
        if command in (1, 2):
            print("command", command)
            break
        time.sleep_ms(100)
    else:
        print("No command")
finally:
    sr.deinit()
