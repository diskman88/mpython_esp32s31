# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""读取土壤湿度传感器的模拟信号。"""


#: 读取土壤湿度传感器的模拟信号。
#: pin: 对应的原生 GPIO 编号。
class SoilHumiditySensor:
    def __init__(self, pin: int) -> None: ...
    #: 返回 0 到 4095 的原始采样值。
    def get_raw_val(self) -> int: ...
    #: 设置触发阈值。超出范围时抛出 ValueError。
    #: threshold: 0 到 4095 的 ADC 读数。
    def set_threshold(self, threshold: int) -> None: ...
    #: 按模块的有效电平方向判断是否达到阈值。
    def detect(self) -> bool: ...
    def deinit(self) -> None: ...
