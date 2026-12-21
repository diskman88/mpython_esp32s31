# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

set(ESP_VISION_USE_BOARD_MANAGER ON)
set(ESP_VISION_BOARD_MANAGER_SETUP_SOURCES "${ESP_VISION_BOARD_DIR}/bmgr/setup_device.c")
set(ESP_VISION_ENABLE_CAMERA OFF)
set(ESP_VISION_ENABLE_LCD_TOUCH OFF)
set(ESP_VISION_ENABLE_AUDIO ON)

if(IDF_VERSION_MAJOR GREATER_EQUAL 6)
    set_property(SOURCE "${CMAKE_SOURCE_DIR}/modespnow.c"
        DIRECTORY "${CMAKE_SOURCE_DIR}" "${CMAKE_CURRENT_SOURCE_DIR}"
        APPEND PROPERTY COMPILE_OPTIONS "-include" "${ESP_VISION_ROOT}/platform/espnow_idf6.h")
endif()

set(ESP_VISION_HEITI_FONT_FILE "${ESP_VISION_ROOT}/assets/heiti_22.c")
include("${ESP_VISION_ROOT}/cmake/labplus.cmake")
