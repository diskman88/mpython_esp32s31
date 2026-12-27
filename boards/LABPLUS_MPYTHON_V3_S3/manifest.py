# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

freeze("$(PORT_DIR)/modules")
package("lpui", base_path="$(ESP_VISION_ROOT)/modules/labplus")
freeze("$(ESP_VISION_ROOT)/modules", ("py_inisetup.py", "_image_codec.py", "_audiofile.py"))
freeze("$(ESP_VISION_ROOT)/boards/LABPLUS_MPYTHON_V3_S3", ("board_inisetup.py", "mpython.py"))
freeze("$(ESP_VISION_ROOT)/modules/labplus", ("qmi8658.py", "ltr308.py", "mmc5603.py"))

# Expansion drivers use caller-supplied GPIOs or buses, with no boot-time probes.
freeze("$(ESP_VISION_ROOT)/modules/labplus", (
    "asrpro.py", "csk6011a.py", "dc01.py", "ledong_mp3.py",
    "ledong_color.py", "ledong_digits.py", "encoder_motor.py",
    "spl06.py", "k230.py", "servo.py", "ir_remote.py", "hcsr04.py", "pm25.py",
    "_lp_analog.py", "gas.py", "ir_obstacle.py", "soil_humidity.py", "water_level.py",
    "ambient_light.py", "apds9960.py", "delvebit.py", "forece.py", "max30102.py",
    "hrcalc.py", "paj7620.py", "sht20.py", "solar.py", "ultrasonic.py", "weather.py",
    "microbit_shield.py", "labplus_R1.py", "r1_remote.py", "mddrv8837.py", "ATGM336H_5N.py",
))
require("dht")
require("ds18x20")
require("neopixel")
include("$(MPY_DIR)/extmod/asyncio")
include("$(MPY_LIB_DIR)/micropython/net/ntptime/manifest.py")
require("umqtt.simple")
require("umqtt.robust")
