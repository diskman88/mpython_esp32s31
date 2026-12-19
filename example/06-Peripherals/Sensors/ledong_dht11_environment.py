# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# 数据线使用 GPIO42。请核对模块型号与上拉电压。
from machine import Pin
from dht import DHT11

sensor = DHT11(Pin(42))
sensor.measure()
temperature, humidity = sensor.temperature(), sensor.humidity()
print("Temperature (C):", temperature, "Humidity (%):", humidity)
