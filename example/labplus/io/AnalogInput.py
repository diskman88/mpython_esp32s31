# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

from machine import ADC, Pin


def sample(pin):
    adc = ADC(Pin(pin))
    try:
        return adc.read_u16()
    finally:
        if hasattr(adc, "deinit"):
            adc.deinit()
