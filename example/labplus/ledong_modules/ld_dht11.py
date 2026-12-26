# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""DHT11 温湿度 · 接线实验。输入本板解析后的 GPIO 编号。"""

import dht
from machine import Pin


def run(gpio):
    sensor = dht.DHT11(Pin(gpio))
    sensor.measure()
    return sensor.temperature(), sensor.humidity()
