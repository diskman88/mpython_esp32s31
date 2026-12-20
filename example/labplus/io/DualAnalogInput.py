# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

from machine import ADC, Pin


def sample(first, second):
    if first == second:
        raise ValueError("two distinct GPIOs required")
    x = ADC(Pin(first))
    try:
        y = ADC(Pin(second))
        try:
            return x.read_u16(), y.read_u16()
        finally:
            if hasattr(y, "deinit"):
                y.deinit()
    finally:
        if hasattr(x, "deinit"):
            x.deinit()
