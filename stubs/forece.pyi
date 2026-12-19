# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""读取力传感器的校验帧。"""

from typing import Any
import mpython

#: 读取力传感器的校验帧。
#: i2c: 可选的总线对象，默认复用主控的 I²C0。
class Forece:
    def __init__(self, i2c: Any = mpython.i2c) -> None: ...
    def read_firmware_version(self) -> str: ...
    #: 返回包含测量值的列表，帧或校验错误时抛出 ValueError。
    def read_sensor_data(self) -> list[int]: ...
    #: 依次返回力（N）与质量（g）。
    def read(self) -> tuple[float, int]: ...
