# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""接收红外遥控信号，支持回调与轮询。"""

from typing import Any

#: 接收红外遥控信号，支持回调与轮询。
#: pin: 对应的原生 GPIO 编号。
class IRReceiver:
    address: int | None
    #: extended: 接受 NEC 16 位地址，始终验证命令反码。
    def __init__(self, pin: int, extended: bool = False) -> None: ...
    #: ESP32 后台缓冲下降沿。定期调用 scan() 取出按键。
    def start_capture(self) -> None: ...
    #: 关闭本接收器安装的中断。
    def deinit(self) -> None: ...
    def set_callback(self, callback: Any = None) -> Any: ...
    def scan(self) -> tuple: ...
