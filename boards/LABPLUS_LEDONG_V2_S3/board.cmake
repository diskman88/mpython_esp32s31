# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

set(ESP_VISION_USE_BOARD_MANAGER ON)
set(ESP_VISION_BOARD_MANAGER_SETUP_SOURCES "${ESP_VISION_BOARD_DIR}/bmgr/setup_device.c"
    "${ESP_VISION_ROOT}/platform/jd9853.c")
set(ESP_VISION_ENABLE_CAMERA ON)
list(APPEND ESP_VISION_BOARD_MANAGER_EXTRA_COMPONENTS espressif__esp32-camera)
# The pinned camera HAL provides DVP capture. GC0328 uses our shared register table.
idf_component_get_property(camera_dir espressif__esp32-camera COMPONENT_DIR)
set_property(SOURCE "${ESP_VISION_BOARD_DIR}/camera.c" DIRECTORY "${CMAKE_SOURCE_DIR}" "${CMAKE_CURRENT_SOURCE_DIR}"
    APPEND PROPERTY INCLUDE_DIRECTORIES "${camera_dir}/driver/private_include")
set(ESP_VISION_ENABLE_LCD_TOUCH OFF)
set(ESP_VISION_ENABLE_RFID ON)
set(ESP_VISION_ENABLE_AUDIO ON)
set(ESP_VISION_ENABLE_AUDIO_SPEECH ON)

if(IDF_VERSION_MAJOR GREATER_EQUAL 6)
    set_property(SOURCE "${CMAKE_SOURCE_DIR}/modespnow.c"
        DIRECTORY "${CMAKE_SOURCE_DIR}" "${CMAKE_CURRENT_SOURCE_DIR}"
        APPEND PROPERTY COMPILE_OPTIONS "-include" "${ESP_VISION_ROOT}/platform/espnow_idf6.h")
endif()

set(ESP_VISION_LEDONG_BOOT_PATH "${ESP_VISION_ROOT}/assets/ledong_v2_boot.jpg")
set(ESP_VISION_HEITI_FONT_FILE "${ESP_VISION_ROOT}/assets/heiti_20.c")
include("${ESP_VISION_ROOT}/cmake/labplus.cmake")
