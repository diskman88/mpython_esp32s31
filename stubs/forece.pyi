# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""读取力传感器的校验帧。"""

from typing import Any

#: 读取力传感器的校验帧。
#: i2c: 必填的 I²C 总线实例。提供 mpython.i2c() 的主控可用它获取共享总线。
class Forece:
    def __init__(self, i2c: Any) -> None: ...
    def read_firmware_version(self) -> str: ...
    #: 返回包含测量值的列表，帧或校验错误时抛出 ValueError。
    def read_sensor_data(self) -> list[int]: ...
    #: 依次返回力（N）与质量（g）。
    def read(self) -> tuple[float, int]: ...
