# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# 读取地址 0x0B 的测距模块。请勿用于 TRIG / ECHO 型号。
from ultrasonic import Ultrasonic

sensor = Ultrasonic()
print("Distance (cm):", sensor.distance())
