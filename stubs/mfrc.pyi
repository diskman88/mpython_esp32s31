# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""使用板载读卡器读取卡片序列号。"""

from typing import Any
import mpython

#: 使用板载读卡器读取卡片序列号。
#: i2c: 可选的总线对象，默认复用主控的 I²C0。
class Rfid:
    def __init__(self, i2c: Any = mpython.i2c, i2c_addr: Any = 47) -> None: ...
    #: 返回十进制卡号字符串，未发现卡片时返回 None。
    def get_serial_num(self) -> str | None: ...
    #: 释放当前实例管理的资源。
    def deinit(self) -> None: ...

#: 使用板载读卡器读取卡片序列号。
#: i2c: 可选的总线对象，默认复用主控的 I²C0。
class Scan_Rfid:
    def __init__(self, i2c: Any = mpython.i2c) -> None: ...
    #: 检测到卡片时返回读卡器对象，否则返回 None。
    def scanning(self) -> Rfid | None: ...

Scan_Rfid_Edu = Scan_Rfid
