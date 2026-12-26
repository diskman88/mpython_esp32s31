# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

from machine import Pin


def sample(left_gpio, right_gpio):
    """Return D1 and D2. The digital Ledong tracker reports 1 over black."""
    if left_gpio == right_gpio:
        raise ValueError("two different pins required")
    left = Pin(left_gpio, Pin.IN)
    right = Pin(right_gpio, Pin.IN)
    return left.value(), right.value()
