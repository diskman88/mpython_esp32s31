# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""模拟粉尘模块 · 接线实验。确认模拟信号电压与引脚顺序。旧版裸探头，AO 接 ADC，PLS 接另一根数字输出。与新版 UART 模块不同。"""

from pm25 import PM25


def run(ao, pls):
    sensor = PM25(ao, pls)
    try:
        return sensor.read()
    finally:
        sensor.deinit()
