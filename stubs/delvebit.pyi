# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""按模块地址读取 DelveBit 测量值。"""

from typing import Any

#: 按模块地址读取 DelveBit 测量值。
#: i2c: 必填的 I²C 总线实例。提供 mpython.i2c() 的主控可用它获取共享总线。
class DelveBit:
    def __init__(self, address: int, i2c: Any) -> None: ...
    #: 返回两个原始字节，电导率未确认换算时使用。
    def read_raw(self) -> bytes: ...
    #: 将有符号原始值除以 100，单位由所连接的模块决定。
    def common_measure(self) -> float: ...
