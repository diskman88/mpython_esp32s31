# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""使用 I²C 读取 SHT20 温度与相对湿度。"""

from typing import Any
import mpython

#: 使用 I²C 读取 SHT20 温度与相对湿度。
#: i2c: 可选的总线对象，默认复用主控的 I²C0。
class SHT20:
    def __init__(self, i2c: Any = mpython.i2c) -> None: ...
    #: 返回摄氏温度。读取或总线通信失败时抛出 OSError。
    def temperature(self) -> float: ...
    #: 返回相对湿度，单位为 %RH。
    def humidity(self) -> float: ...
