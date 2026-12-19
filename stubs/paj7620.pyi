# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""读取 PAJ7620 手势识别结果。"""

from typing import Any
import mpython

#: 读取 PAJ7620 手势识别结果。
#: i2c: 可选的总线对象，默认复用主控的 I²C0。
class PAJ7620:
    def __init__(self, i2c: Any = mpython.i2c, *, profile: Any = None) -> None: ...
    def paj7620WriteReg(self, addr: Any, cmd: Any) -> Any: ...
    def paj7620ReadReg(self, addr: Any, qty: Any) -> bytes: ...
    def paj7620SelectBank(self, bank: Any) -> Any: ...
    #: 返回手势编号，0 表示未识别。
    def return_gesture(self) -> int: ...
