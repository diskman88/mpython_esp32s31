# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
#
# SPDX-License-Identifier: Apache-2.0

if(NOT DEFINED ESP_VISION_IDF_OVERLAY)
    set(ESP_VISION_IDF_OVERLAY "unknown")
endif()

if(NOT ESP_VISION_IDF_OVERLAY STREQUAL "release6.1")
    message(FATAL_ERROR
        "LABPLUS_LEDONG_MAX_S31 is supported only with ESP-IDF release/v6.1. "
        "Current overlay: ${ESP_VISION_IDF_OVERLAY}. "
        "Source an ESP-IDF release/v6.1 environment before building this board."
    )
endif()

set(ESP_VISION_USE_BOARD_MANAGER ON)
set(ESP_VISION_ENABLE_BARCODE ON)
set(ESP_VISION_ENABLE_GC0328 ON)
set(ESP_VISION_ENABLE_FACE_RECOGNITION ON)
set(ESP_VISION_ENABLE_AUDIO ON)
set(ESP_VISION_ENABLE_AUDIO_SPEECH ON)
set(ESP_VISION_ENABLE_XIAOZHI ON)
set(ESP_VISION_ENABLE_RFID ON)

# The final ELF stub inherits all component include paths. With NimBLE the
# command exceeds CreateProcess's 32K limit on Windows. Defer to the root
# directory so component builds keep their normal compiler invocations.
if(CMAKE_HOST_WIN32 AND CMAKE_GENERATOR MATCHES "Ninja")
    cmake_language(DEFER DIRECTORY "${CMAKE_SOURCE_DIR}" CALL set CMAKE_NINJA_FORCE_RESPONSE_FILE ON)
endif()

# Keep the radio stack small without changing vision kernel optimizations.
idf_component_get_property(ledong_bt bt COMPONENT_LIB)
target_compile_options(${ledong_bt} PRIVATE -Os)

# Limit the IDF 6 compatibility shim to the upstream ESP-NOW binding.
set_property(SOURCE "${CMAKE_SOURCE_DIR}/modespnow.c"
    DIRECTORY "${CMAKE_SOURCE_DIR}" "${CMAKE_CURRENT_SOURCE_DIR}"
    APPEND PROPERTY COMPILE_OPTIONS "-include" "${ESP_VISION_ROOT}/platform/espnow_idf6.h")

# The board enables these devices in its defaults. Link their components
# even if the manager evaluates the upstream conditional deps before Kconfig.
idf_component_get_property(ledong_board_manager espressif__esp_board_manager COMPONENT_LIB)
target_link_libraries(${ledong_board_manager} PRIVATE
    idf::espressif__esp_lcd_panel_io_additions
    idf::espressif__esp_lcd_touch
)

set(ESP_VISION_BOARD_MANAGER_SETUP_SOURCES
    "${ESP_VISION_BOARD_DIR}/bmgr/setup_device.c"
)

# Enable PARLIO VSYNC when the ESP-IDF RGB driver provides the patched API.
set(ledong_rgb_header "$ENV{IDF_PATH}/components/esp_lcd/rgb/include/esp_lcd_panel_rgb.h")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${ledong_rgb_header}")
file(STRINGS "${ledong_rgb_header}" ledong_parlio_vsync_api
    REGEX "esp_lcd_rgb_parlio_vsync_config_t [*]parlio_vsync")
if(ledong_parlio_vsync_api)
    # IDF 6 compiles the board source in both the project and main component.
    set_property(SOURCE "${ESP_VISION_BOARD_DIR}/bmgr/setup_device.c"
        DIRECTORY "${CMAKE_SOURCE_DIR}" "${CMAKE_CURRENT_SOURCE_DIR}"
        APPEND PROPERTY COMPILE_DEFINITIONS ESP_VISION_LEDONG_PARLIO_VSYNC=1)
endif()

set(ESP_VISION_LEDONG_BOOT_PATH "${ESP_VISION_ROOT}/assets/ledong_boot.jpg")
set(ESP_VISION_HEITI_FONT_FILE "${ESP_VISION_ROOT}/assets/heiti_22.c")
include("${ESP_VISION_ROOT}/cmake/labplus.cmake")
