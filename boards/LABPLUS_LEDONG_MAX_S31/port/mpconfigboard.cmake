set(IDF_TARGET esp32s31)

# Keep the native widgets and panel adapter together for Ledong Max.
if(NOT DEFINED ESP_VISION_ENABLE_LVGL_EXPERIMENTAL)
    set(ESP_VISION_ENABLE_LVGL_EXPERIMENTAL ON)
endif()

set(SDKCONFIG_DEFAULTS
    boards/sdkconfig.base
    boards/sdkconfig.ble
    boards/sdkconfig.esp_vision_audio
    boards/LABPLUS_LEDONG_MAX_S31/sdkconfig.s31_ledong_max
    boards/LABPLUS_LEDONG_MAX_S31/sdkconfig.defaults.board
    boards/LABPLUS_LEDONG_MAX_S31/sdkconfig.board
)

set(MICROPY_PY_BTREE OFF)
