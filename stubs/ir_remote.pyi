# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""接收红外遥控信号，支持回调与轮询。"""

from typing import Any

#: 接收红外遥控信号，支持回调与轮询。
#: pin: 对应的原生 GPIO 编号。
class IRReceiver:
    def __init__(self, pin: int) -> None: ...
    def set_callback(self, callback: Any = None) -> Any: ...
    def scan(self) -> tuple: ...
