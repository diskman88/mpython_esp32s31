# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# 示例用 GPIO42 触发、GPIO43 接收。先核对 ECHO 电平，按需加电平转换。
from hcsr04 import HCSR04

sensor = HCSR04(42, 43)
try:
    print("Distance (cm):", sensor.distance_cm())
except OSError as exc:
    print("Check the echo signal:", exc)
