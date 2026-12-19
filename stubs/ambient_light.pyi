# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""读取外接 I²C 光照传感器，板载光照请使用 mpython.light。"""

from typing import Any
import mpython

#: 读取外接 I²C 光照传感器，板载光照请使用 mpython.light。
#: i2c: 可选的总线对象，默认复用主控的 I²C0。
class AmbientLight:
    def __init__(self, i2c: Any = mpython.i2c) -> None: ...
    def getLight(self) -> int: ...
