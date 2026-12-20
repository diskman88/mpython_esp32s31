# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

from machine import PWM, Pin


def idle(pin, freq):
    # Active-high loads only. Release the returned PWM with deinit().
    return PWM(Pin(pin), freq=freq, duty_u16=0)
