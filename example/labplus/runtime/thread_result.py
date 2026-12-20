# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import _thread
import time


def calculate(lock, result):
    total = sum(i * i for i in range(100))
    with lock:
        result.append(total)


lock = _thread.allocate_lock()
result = []
start = time.ticks_ms()
_thread.start_new_thread(calculate, (lock, result))
while time.ticks_diff(time.ticks_ms(), start) < 2000:
    with lock:
        if result:
            print(result[0])
            break
    time.sleep_ms(10)
else:
    raise OSError("Worker timed out")
