# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

freeze("$(PORT_DIR)/modules")
package("lpui", base_path="$(ESP_VISION_ROOT)/modules/labplus")
freeze("$(ESP_VISION_ROOT)/modules", "py_inisetup.py")
freeze("$(ESP_VISION_ROOT)/boards/ESP32_P4X_VISION", "board_inisetup.py")
include("$(MPY_DIR)/extmod/asyncio")
require("neopixel")
