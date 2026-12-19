# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""在彩屏上使用兼容的单色绘图接口。"""

from typing import Any

#: 在彩屏上使用兼容的单色绘图接口。
class OLED:
    def fill(self, type: Any = 0) -> None: ...
    def show(self) -> None: ...
    def DispChar(self, text: Any, x: int = 10, y: int = 10, type: Any = 1, wrap: bool = False) -> Any: ...
    #: 释放当前实例管理的资源。
    def deinit(self) -> None: ...

oled: OLED
