# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

freeze("$(PORT_DIR)/modules")
package("lpui", base_path="$(ESP_VISION_ROOT)/modules/labplus")
freeze("$(ESP_VISION_ROOT)/modules", "py_inisetup.py")
freeze("$(ESP_VISION_ROOT)/boards/LABPLUS_LEDONG_MAX_S31", "board_inisetup.py")
freeze("$(ESP_VISION_ROOT)/boards/LABPLUS_LEDONG_MAX_S31", "mpython.py")
freeze("$(ESP_VISION_ROOT)/modules", "_image_codec.py")
freeze("$(ESP_VISION_ROOT)/modules", "_audiofile.py")
freeze("$(ESP_VISION_ROOT)/example/06-Peripherals/Sensors", "rfid_wallet_demo.py")
include("$(MPY_DIR)/extmod/asyncio")
include("$(MPY_LIB_DIR)/micropython/net/ntptime/manifest.py")

# Shared drivers accept native GPIO numbers or a caller-owned bus.
freeze("$(ESP_VISION_ROOT)/modules/labplus", (
    "servo.py",
    "ir_remote.py",
    "pm25.py",
    "ambient_light.py",
    "apds9960.py",
    "delvebit.py",
    "forece.py",
    "max30102.py",
    "mfrc.py",
    "sc7u22.py",
    "ltr308.py",
    "mmc5603.py",
    "spl06.py",
    "stm8.py",
    "paj7620.py",
    "sht20.py",
    "solar.py",
    "ultrasonic.py",
    "_lp_analog.py",
    "gas.py",
    "hcsr04.py",
    "ir_obstacle.py",
    "soil_humidity.py",
    "water_level.py",
    "ATGM336H_5N.py",
    "camera_uart.py",
    "asrpro.py", "csk6011a.py", "dc01.py", "ledong_mp3.py",
    "ledong_color.py", "ledong_digits.py", "encoder_motor.py",
    "k230.py",
    "helloFly.py",
    "hrcalc.py",
    "mddrv8837.py",
    "weather.py",
    "xgo.py",
))

# Select shared modules per board. Keep their imports in this manifest.
freeze("$(ESP_VISION_ROOT)/modules/labplus", (
    "bluebit.py",
    "educore.py",
    "mpython_i18n.py",
    "siot.py",
    "smart_home_mqtt.py",
    "smart_home_rules.py",
    "tinywebio.py",
))
require("dht")
require("ds18x20")
require("neopixel")
require("umqtt.simple")
require("umqtt.robust")
