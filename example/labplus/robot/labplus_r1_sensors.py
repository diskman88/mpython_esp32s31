# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Read LabPlus R1 sensors without sending wheel or calibration commands."""
from labplus_R1 import Robot

car = Robot()
print("ID, version:", hex(car.dev_id()), hex(car.version()))
print("Light:", car.light())
print("Line ADC, bits:", car.line(), bin(car.line_dig()))
print("Calibration:", car.cal_status())
