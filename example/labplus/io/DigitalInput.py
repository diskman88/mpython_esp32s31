# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

from machine import Pin


def sample(pin, active_level):
    return Pin(pin, Pin.IN).value() == active_level
