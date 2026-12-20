# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""按模块地址读取 DelveBit 测量值。"""

from typing import Any

#: 按模块地址读取 DelveBit 测量值。
#: i2c: 必填的 I²C 总线实例。乐动掌控Max 可用 mpython.i2c() 获取共享总线。
class DelveBit:
    def __init__(self, address: int, i2c: Any) -> None: ...
    #: 将有符号原始值除以 100，单位由所连接的模块决定。
    def common_measure(self) -> float: ...
