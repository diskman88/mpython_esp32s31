# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
from machine import I2C, SoftI2C


class SC7U22:
    def __init__(self, i2c: I2C | SoftI2C, address: int = 0x18) -> None: ...
    def read(self) -> tuple[float, float, float, float, float, float]:
        """Return three-axis acceleration (m/s²) and angular velocity (degrees/s)."""
        ...
    def deinit(self) -> None: ...
