# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

freeze("$(PORT_DIR)/modules")
freeze("$(ESP_VISION_ROOT)/modules", "py_inisetup.py")
freeze("$(ESP_VISION_ROOT)/boards/LABPLUS_LEDONG_MAX_S31", "board_inisetup.py")
freeze("$(ESP_VISION_ROOT)/boards/LABPLUS_LEDONG_MAX_S31", ("mpython.py", "servo.py", "hcsr04.py"))
freeze("$(ESP_VISION_ROOT)/boards/LABPLUS_LEDONG_MAX_S31", "mpython_tft.py")
freeze("$(ESP_VISION_ROOT)/boards/LABPLUS_LEDONG_MAX_S31", "ledong_sensors.py")
freeze("$(ESP_VISION_ROOT)/boards/LABPLUS_LEDONG_MAX_S31", "_audiofile.py")
freeze("$(ESP_VISION_ROOT)/example/06-Peripherals/Sensors", "rfid_wallet_demo.py")
freeze("$(ESP_VISION_ROOT)/example/06-Peripherals/03-Touch", "touch_lcd.py")
include("$(MPY_DIR)/extmod/asyncio")
include("$(MPY_LIB_DIR)/micropython/net/ntptime/manifest.py")

# Labplus classroom modules share the existing drivers and MicroPython libraries.
freeze("$(ESP_VISION_ROOT)/boards/LABPLUS_LEDONG_MAX_S31/extensions")
require("dht")
require("ds18x20")
require("neopixel")
require("umqtt.simple")
require("umqtt.robust")
