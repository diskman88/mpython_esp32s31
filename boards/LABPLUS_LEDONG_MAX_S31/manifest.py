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

# Opt in per board. Private protocol implementations use the _lp_ prefix.
freeze("$(ESP_VISION_ROOT)/drivers/labplus", (
    "labplus_io.py",
    "_lp_ambient_light.py",
    "_lp_analog.py",
    "_lp_apds9960.py",
    "_lp_delvebit.py",
    "_lp_forece.py",
    "_lp_gas.py",
    "_lp_hcsr04.py",
    "_lp_i2c.py",
    "_lp_ir_obstacle.py",
    "_lp_max30102.py",
    "_lp_paj7620.py",
    "_lp_sht20.py",
    "_lp_soil_humidity.py",
    "_lp_solar.py",
    "_lp_ultrasonic.py",
    "_lp_water_level.py",
    "ATGM336H_5N.py",
    "camera_uart.py",
    "helloFly.py",
    "hrcalc.py",
    "mddrv8837.py",
    "weather.py",
    "xgo.py",
))

# Labplus classroom modules share the existing drivers and MicroPython libraries.
freeze("$(ESP_VISION_ROOT)/boards/LABPLUS_LEDONG_MAX_S31/extensions")
require("dht")
require("ds18x20")
require("neopixel")
require("umqtt.simple")
require("umqtt.robust")
