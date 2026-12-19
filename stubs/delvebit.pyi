# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""按模块地址读取 DelveBit 测量值。"""

from typing import Any
import mpython

#: 按模块地址读取 DelveBit 测量值。
#: i2c: 可选的总线对象，默认复用主控的 I²C0。
class DelveBit:
    def __init__(self, address: int, i2c: Any = mpython.i2c) -> None: ...
    #: 将有符号原始值除以 100，单位由所连接的模块决定。
    def common_measure(self) -> float: ...
