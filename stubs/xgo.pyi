# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""通过 UART 读取机器狗电池与固件信息。"""

from typing import Any

#: 通过 UART 读取机器狗电池与固件信息。
class XGO:
    def __init__(self, uart: Any) -> None: ...
    def read_battery(self) -> int: ...
    #: 返回设备固件标识字符串。
    def read_firmware(self) -> str: ...
