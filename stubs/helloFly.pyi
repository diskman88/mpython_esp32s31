# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""编码和解析飞行器控制数据包。"""

from typing import Any
#: 编码和解析飞行器控制数据包。
def pyLink_pack(fun: Any, buff: Any) -> Any: ...
#: 编码和解析飞行器控制数据包。
def unpack(packet: Any) -> Any: ...
