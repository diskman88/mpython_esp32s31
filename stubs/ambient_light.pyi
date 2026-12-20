# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""读取外接 I²C 光照传感器，板载光照请使用 mpython.light。"""

from typing import Any

#: 读取外接 I²C 光照传感器，板载光照请使用 mpython.light。
#: i2c: 必填的 I²C 总线实例。乐动掌控Max 可用 mpython.i2c() 获取共享总线。
class AmbientLight:
    def __init__(self, i2c: Any) -> None: ...
    def getLight(self) -> int: ...
