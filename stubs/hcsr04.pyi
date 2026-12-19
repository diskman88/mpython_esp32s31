# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
from machine import Pin
#: 使用两个独立 GPIO 连接 HC-SR04。连接 ECHO 前确认回波电平与主控兼容。
#: trigger_pin: 触发输出的原生 GPIO 编号或 Pin 对象。
#: echo_pin: 回波输入的原生 GPIO 编号或 Pin 对象。
#: echo_timeout_us: 等待回波的时限，单位为微秒。
class HCSR04:
    def __init__(self, trigger_pin: int | Pin, echo_pin: int | Pin, echo_timeout_us: int = 30000) -> None: ...
    #: 返回整数毫米。等待回波超时会抛出 OSError。
    def distance_mm(self) -> int: ...
    #: 返回厘米数。等待回波超时会抛出 OSError。
    def distance_cm(self) -> float: ...
