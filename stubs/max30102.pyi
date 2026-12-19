# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""采集 MAX30102 的红光与红外通道数据。"""

from typing import Any
import mpython

#: 采集 MAX30102 的红光与红外通道数据。
#: i2c: 可选的总线对象，默认复用主控的 I²C0。
class MAX30102:
    def __init__(self, i2c: Any = mpython.i2c) -> None: ...
    def shutdown(self) -> None: ...
    def reset(self) -> None: ...
    def setup(self) -> None: ...
    #: 返回一组红光与红外原始采样。
    def read_fifo(self) -> tuple[int, int]: ...
    #: 依次返回红光和红外采样列表。
    #: amount: 每个通道的采样点数。
    def read_sequential(self, amount: int = 100) -> tuple[list, list]: ...
