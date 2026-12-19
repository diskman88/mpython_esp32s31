# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

from labplus_io import DigitalInput


def sample(pin, active_level, debounce_ms=0):
    with DigitalInput(pin) as sensor:
        return sensor.active(active_level, debounce_ms)


# 若已确认 GPIO42 低电平有效，可调用 print(sample(42, 0))
