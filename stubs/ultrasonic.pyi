# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""通过 I²C 读取超声波测距模块，双 GPIO 型号请使用 hcsr04。"""

from typing import Any
import mpython

#: 通过 I²C 读取超声波测距模块，双 GPIO 型号请使用 hcsr04。
#: i2c: 可选的总线对象，默认复用主控的 I²C0。
class Ultrasonic:
    def __init__(self, i2c: Any = mpython.i2c) -> None: ...
    #: 返回距离，单位为厘米，最大读数为 200。
    def distance(self) -> float: ...
