set(IDF_TARGET esp32s3)

if(NOT DEFINED ESP_VISION_ENABLE_LVGL_EXPERIMENTAL)
    set(ESP_VISION_ENABLE_LVGL_EXPERIMENTAL ON)
endif()

set(SDKCONFIG_DEFAULTS
    boards/sdkconfig.base
    boards/sdkconfig.ble
    boards/sdkconfig.esp_vision_audio
    boards/LABPLUS_MPYTHON_V3_S3/sdkconfig.s3_mpython_v3
    boards/LABPLUS_MPYTHON_V3_S3/sdkconfig.defaults.board
    boards/LABPLUS_MPYTHON_V3_S3/sdkconfig.board
)

set(MICROPY_PY_BTREE OFF)
