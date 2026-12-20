# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""使用 I²C 读取 SHT20 温度与相对湿度。"""

from typing import Any

#: 使用 I²C 读取 SHT20 温度与相对湿度。
#: i2c: 必填的 I²C 总线实例。乐动掌控Max 可用 mpython.i2c() 获取共享总线。
class SHT20:
    def __init__(self, i2c: Any) -> None: ...
    #: 返回摄氏温度。读取或总线通信失败时抛出 OSError。
    def temperature(self) -> float: ...
    #: 返回相对湿度，单位为 %RH。
    def humidity(self) -> float: ...
