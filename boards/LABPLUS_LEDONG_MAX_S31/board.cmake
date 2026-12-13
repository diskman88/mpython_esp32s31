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
list(APPEND ESP_VISION_BOARD_MANAGER_EXTRA_COMPONENTS espressif__esp_codec_dev espressif__esp_audio_codec espressif__esp_audio_simple_player espressif__esp-sr espressif__esp_xiaozhi abobija__rc522 waveshare__qmi8658 ningzixi__spl06)
set(ESP_VISION_BOARD_AUDIO_SOURCES
    "${ESP_VISION_BOARD_DIR}/audio.c"
    "${ESP_VISION_BOARD_DIR}/speech_model.c"
    "${ESP_VISION_ROOT}/modules/py_audio.c"
    "${ESP_VISION_ROOT}/modules/py_audio_codec.c"
    "${ESP_VISION_ROOT}/modules/py_audio_tts.c"
    "${ESP_VISION_ROOT}/modules/py_audio_sr.c"
    "${ESP_VISION_ROOT}/modules/py_xiaozhi.c"
)
set(ESP_VISION_BOARD_RFID_SOURCES
    "${ESP_VISION_BOARD_DIR}/rfid.c"
    "${ESP_VISION_ROOT}/modules/py_rfid.c"
)
set(ESP_VISION_BOARD_ENV_SOURCES
    "${ESP_VISION_BOARD_DIR}/environment.c"
    "${ESP_VISION_BOARD_DIR}/mpython_adc.c"
    "${ESP_VISION_BOARD_DIR}/mpython_icons.c"
    "${ESP_VISION_ROOT}/modules/py_environment.c"
)
set(ESP_VISION_BOARD_SHIELD_SOURCES
    "${ESP_VISION_BOARD_DIR}/shield.c"
    "${ESP_VISION_ROOT}/modules/py_shield.c"
)

# The board enables these devices in its defaults. Link their components
# even if the manager evaluates the upstream conditional deps before Kconfig.
idf_component_get_property(ledong_board_manager espressif__esp_board_manager COMPONENT_LIB)
target_link_libraries(${ledong_board_manager} PRIVATE
    idf::espressif__esp_lcd_panel_io_additions
    idf::espressif__esp_lcd_touch
    idf::espressif__esp_codec_dev
)

# Preserve the HTTP status from the Xiaozhi bootstrap for actionable errors.
idf_component_get_property(ledong_xiaozhi espressif__esp_xiaozhi COMPONENT_LIB)
target_compile_definitions(${ledong_xiaozhi} PRIVATE
    esp_http_client_get_status_code=esp_vision_xiaozhi_http_status
)

set(ESP_VISION_BOARD_MANAGER_SETUP_SOURCES
    "${ESP_VISION_BOARD_DIR}/bmgr/setup_device.c"
    "${ESP_VISION_BOARD_DIR}/sensors/gc0328/gc0328.c"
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
