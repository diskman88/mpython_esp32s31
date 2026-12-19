# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""通过用户提供的 UART 读取和解析 NMEA RMC 定位语句。"""

from typing import Any

#: 通过用户提供的 UART 读取和解析 NMEA RMC 定位语句。
class GPS:
    def __init__(self, uart: Any) -> None: ...
    def GNSS_Read(self) -> Any: ...
    #: 解析最近接收的定位语句，返回是否有效。
    def GNSS_Parese(self) -> bool: ...

BDS = GPS
