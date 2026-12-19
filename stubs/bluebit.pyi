# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""兼容旧课程的模块导出，新增程序优先导入独立驱动。"""

from forece import Forece as Forece
from solar import SolarPanel as SolarPanel
from ATGM336H_5N import GPS as GPS, BDS as BDS
from max30102 import MAX30102 as MAX30102
from weather import WEATHER as WEATHER
from pm25 import PM25 as PM25
from paj7620 import PAJ7620 as PAJ7620
from apds9960 import Gesture as Gesture
from mfrc import Scan_Rfid as Scan_Rfid, Scan_Rfid_Edu as Scan_Rfid_Edu
from sht20 import SHT20 as SHT20
from ultrasonic import Ultrasonic as Ultrasonic
from ambient_light import AmbientLight as AmbientLight
from delvebit import DelveBit as DelveBit
from gas import GasSensor as GasSensor
from ir_obstacle import IRObstacle as IRObstacle
from water_level import WaterLevelSensor as WaterLevelSensor
from soil_humidity import SoilHumiditySensor as SoilHumiditySensor
