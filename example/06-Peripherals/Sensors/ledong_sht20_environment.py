# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# 读取共享 I²C 总线上的 SHT20，确认地址 0x40 没有冲突。
from sht20 import SHT20

sensor = SHT20()
print("Temperature (C):", sensor.temperature())
print("Relative humidity (%):", sensor.humidity())
