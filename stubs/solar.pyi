# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""读取四路光照并控制追光面板舵机。"""

from typing import Any

#: 读取四路光照并控制追光面板舵机。
#: i2c: 必填的 I²C 总线实例。乐动掌控Max 可用 mpython.i2c() 获取共享总线。
class SolarPanel:
    def __init__(self, i2c: Any) -> None: ...
    #: 选择追光舵机并设置角度。
    #: servo_num: 舵机编号，取 1 或 2。
    #: angle: 角度，单位为度。
    def set_servo(self, servo_num: int, angle: int) -> None: ...
    #: 按通道顺序返回四路光照读数。
    def get_light_val(self) -> tuple[int, int, int, int]: ...
