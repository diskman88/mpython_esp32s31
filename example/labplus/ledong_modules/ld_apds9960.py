# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""APDS9960 光照与手势 · 接线实验。传入已核实地址的共享 I²C 总线。不要释放公共总线。乐动手势模块使用 APDS9960。不同于 PAJ7620 或摄像头识别。"""

from apds9960 import Gesture
import time


def run(bus):
    sensor = Gesture(bus)
    sensor.enableGestureSensor()
    for _ in range(100):
        if sensor.isGestureAvailable():
            return sensor.readGesture()
        time.sleep_ms(50)
