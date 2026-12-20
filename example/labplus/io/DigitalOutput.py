# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

from machine import Pin


def idle(pin, active_level):
    if active_level not in (0, 1):
        raise ValueError("verify the active level")
    return Pin(pin, Pin.OUT, value=1 - active_level)
