set(IDF_TARGET esp32s31)

# Keep the native widgets and panel adapter together for Ledong Max.
if(NOT DEFINED ESP_VISION_ENABLE_LVGL_EXPERIMENTAL)
    set(ESP_VISION_ENABLE_LVGL_EXPERIMENTAL ON)
endif()

option(ESP_VISION_LEDONG_FLASH_32MB "Use the 32 MiB Ledong MAX S31 flash layout" OFF)
if(ESP_VISION_LEDONG_FLASH_32MB)
    set(ledong_flash_config sdkconfig.flash32)
else()
    set(ledong_flash_config sdkconfig.flash16)
endif()

set(SDKCONFIG_DEFAULTS
    boards/sdkconfig.base
    boards/sdkconfig.ble
    boards/sdkconfig.esp_vision_audio
    boards/LABPLUS_LEDONG_MAX_S31/sdkconfig.s31_ledong_max
    boards/LABPLUS_LEDONG_MAX_S31/sdkconfig.defaults.board
    boards/LABPLUS_LEDONG_MAX_S31/sdkconfig.board
    boards/LABPLUS_LEDONG_MAX_S31/${ledong_flash_config}
)

set(MICROPY_PY_BTREE OFF)
