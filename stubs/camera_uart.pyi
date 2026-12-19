# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""使用已配置的 UART 收发外接相机命令。"""

from typing import Any

#: 使用已配置的 UART 收发外接相机命令。
class CameraUART:
    def __init__(self, uart: Any, model: Any) -> None: ...
    def send(self, cmd: Any, cmd_type: Any, cmd_data: Any = b'') -> Any: ...
    def receive(self) -> Any: ...
