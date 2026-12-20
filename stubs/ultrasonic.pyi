# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""通过 I²C 读取超声波测距模块，双 GPIO 型号请使用 hcsr04。"""

from typing import Any

#: 通过 I²C 读取超声波测距模块，双 GPIO 型号请使用 hcsr04。
#: i2c: 必填的 I²C 总线实例。乐动掌控Max 可用 mpython.i2c() 获取共享总线。
class Ultrasonic:
    def __init__(self, i2c: Any) -> None: ...
    #: 返回距离，单位为厘米，最大读数为 200。
    def distance(self) -> float: ...
