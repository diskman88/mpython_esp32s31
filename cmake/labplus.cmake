# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
#
# SPDX-License-Identifier: Apache-2.0

# Board Manager dependencies must be known before the generator runs.
set(LABPLUS_MODULE_SOURCES "${ESP_VISION_ROOT}/platform/labplus_reset.c")
if(MICROPY_BOARD MATCHES "^(LABPLUS_Z20|LABPLUS_MPYTHON_V3_S3)$")
    list(APPEND LABPLUS_MODULE_SOURCES "${ESP_VISION_ROOT}/modules/py_ir_edges.c")
endif()

if(ESP_VISION_ENABLE_FACE_RECOGNITION)
    list(APPEND LABPLUS_MODULE_SOURCES "${ESP_VISION_ROOT}/platform/face_recognizer.cpp")
endif()

if(ESP_VISION_ENABLE_GC0328)
    list(APPEND LABPLUS_MODULE_SOURCES "${ESP_VISION_ROOT}/platform/sensors/gc0328/gc0328.c")
    list(APPEND IDF_COMPONENTS espressif__esp_cam_sensor espressif__esp_sccb_intf)
endif()

if(ESP_VISION_ENABLE_AUDIO)
    if(NOT ESP_VISION_USE_BOARD_MANAGER)
        message(FATAL_ERROR "audio requires ESP Board Manager")
    endif()
    list(APPEND LABPLUS_MODULE_SOURCES
        "${ESP_VISION_ROOT}/platform/audio.c"
        "${ESP_VISION_ROOT}/modules/py_audio.c"
        "${ESP_VISION_ROOT}/modules/py_audio_codec.c"
    )
    list(APPEND ESP_VISION_BOARD_MANAGER_EXTRA_COMPONENTS
        espressif__esp_codec_dev espressif__esp_audio_codec espressif__esp_audio_simple_player)
    # The manager may evaluate conditional dependencies before board Kconfig.
    idf_component_get_property(audio_manager espressif__esp_board_manager COMPONENT_LIB)
    target_link_libraries(${audio_manager} PRIVATE idf::espressif__esp_codec_dev)
    # Scope retries to the codec control transport. Board Manager still creates
    # the devices and owns the bus, clock, addresses and codec configuration.
    idf_component_get_property(codec_lib espressif__esp_codec_dev COMPONENT_LIB)
    idf_component_get_property(codec_dir espressif__esp_codec_dev COMPONENT_DIR)
    set_property(SOURCE "${codec_dir}/platform/audio_codec_ctrl_i2c.c"
        TARGET_DIRECTORY ${codec_lib} APPEND PROPERTY COMPILE_DEFINITIONS
        i2c_master_bus_add_device=esp_vision_audio_i2c_add
        i2c_master_transmit=esp_vision_audio_i2c_write
        i2c_master_transmit_receive=esp_vision_audio_i2c_read)
    list(APPEND LABPLUS_MODULE_SOURCES "${ESP_VISION_ROOT}/platform/audio_i2c.c")
    if(ESP_VISION_ENABLE_AUDIO_SPEECH)
        list(APPEND LABPLUS_MODULE_SOURCES
            "${ESP_VISION_ROOT}/platform/speech_model.c"
            "${ESP_VISION_ROOT}/modules/py_audio_tts.c"
            "${ESP_VISION_ROOT}/modules/py_audio_sr.c"
        )
        list(APPEND ESP_VISION_BOARD_MANAGER_EXTRA_COMPONENTS espressif__esp-sr)
    endif()
    if(ESP_VISION_ENABLE_XIAOZHI)
        list(APPEND LABPLUS_MODULE_SOURCES "${ESP_VISION_ROOT}/modules/py_xiaozhi.c")
        list(APPEND ESP_VISION_BOARD_MANAGER_EXTRA_COMPONENTS espressif__esp_xiaozhi)
        # Preserve the HTTP status from the Xiaozhi bootstrap for actionable errors.
        idf_component_get_property(xiaozhi_lib espressif__esp_xiaozhi COMPONENT_LIB)
        target_compile_definitions(${xiaozhi_lib} PRIVATE
            esp_http_client_get_status_code=esp_vision_xiaozhi_http_status)
    endif()
elseif(ESP_VISION_ENABLE_AUDIO_SPEECH OR ESP_VISION_ENABLE_XIAOZHI)
    message(FATAL_ERROR "Speech and Xiaozhi require ESP_VISION_ENABLE_AUDIO")
endif()

if(ESP_VISION_ENABLE_RFID)
    list(APPEND LABPLUS_MODULE_SOURCES
        "${ESP_VISION_ROOT}/platform/rfid.c"
        "${ESP_VISION_ROOT}/modules/py_rfid.c"
    )
endif()

# Called after the platform target exists. Keep the caller's source and QSTR lists.
macro(esp_vision_configure_board_modules)
    list(APPEND ESP_VISION_MODULE_SOURCES ${LABPLUS_MODULE_SOURCES})

    foreach(feature AUDIO AUDIO_SPEECH XIAOZHI FACE_RECOGNITION)
        if(ESP_VISION_ENABLE_${feature})
            target_compile_definitions(usermod_esp_vision_platform INTERFACE ESP_VISION_ENABLE_${feature}=1)
            list(APPEND MICROPY_CPP_DEF_EXTRA ESP_VISION_ENABLE_${feature}=1)
        endif()
    endforeach()

    if(ESP_VISION_ENABLE_RFID)
        list(APPEND IDF_COMPONENTS abobija__rc522)
        idf_component_get_property(rc522_lib abobija__rc522 COMPONENT_LIB)
        get_target_property(rc522_includes ${rc522_lib} INTERFACE_INCLUDE_DIRECTORIES)
        target_include_directories(usermod_esp_vision_platform INTERFACE ${rc522_includes})
    endif()

    if(ESP_VISION_LEDONG_BOOT_PATH)
        set(ESP_VISION_LEDONG_BOOT_ASM "${CMAKE_BINARY_DIR}/ledong_boot.S")
        configure_file("${ESP_VISION_ROOT}/cmake/ledong_boot.S.in" "${ESP_VISION_LEDONG_BOOT_ASM}" @ONLY)
        set_source_files_properties("${ESP_VISION_LEDONG_BOOT_ASM}" PROPERTIES OBJECT_DEPENDS "${ESP_VISION_LEDONG_BOOT_PATH}")
        target_sources(usermod_esp_vision_platform INTERFACE "${ESP_VISION_LEDONG_BOOT_ASM}")
    endif()

    if(ESP_VISION_HEITI_FONT_FILE)
        set(ESP_VISION_HEITI_SOURCE "${CMAKE_BINARY_DIR}/esp_vision_heiti.c")
        set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS
            "${ESP_VISION_HEITI_FONT_FILE}" "${ESP_VISION_ROOT}/tools/prepare_heiti_font.py")
        execute_process(
            COMMAND "${PYTHON}" "${ESP_VISION_ROOT}/tools/prepare_heiti_font.py"
                "${ESP_VISION_HEITI_FONT_FILE}" "${ESP_VISION_HEITI_SOURCE}"
            RESULT_VARIABLE ESP_VISION_HEITI_RESULT)
        if(NOT ESP_VISION_HEITI_RESULT EQUAL 0)
            message(FATAL_ERROR "Failed to prepare the shared Chinese font")
        endif()
        set_source_files_properties("${ESP_VISION_HEITI_SOURCE}" PROPERTIES GENERATED TRUE)
        target_sources(usermod_esp_vision_platform INTERFACE "${ESP_VISION_HEITI_SOURCE}")
        target_include_directories(usermod_esp_vision_platform INTERFACE "${ESP_VISION_ROOT}/platform")
        # The standalone renderer must use the same pixel metrics as LVGL.
        foreach(metric IN ITEMS line_height base_line)
            file(STRINGS "${ESP_VISION_HEITI_FONT_FILE}" font_metric REGEX "^[ ]*[.]${metric} *= *[0-9]+,")
            if(NOT font_metric MATCHES "= *([0-9]+),")
                message(FATAL_ERROR "Missing ${metric} in ${ESP_VISION_HEITI_FONT_FILE}")
            endif()
            set(heiti_${metric} "${CMAKE_MATCH_1}")
        endforeach()
        target_compile_definitions(usermod_esp_vision_platform INTERFACE ESP_VISION_HAS_HEITI_FONT=1
            ESP_VISION_FONT_LINE_HEIGHT=${heiti_line_height} ESP_VISION_FONT_BASELINE=${heiti_base_line})
        list(APPEND MICROPY_CPP_DEF_EXTRA ESP_VISION_HAS_HEITI_FONT=1)
    endif()

    if(ESP_VISION_ENABLE_LVGL_EXPERIMENTAL)
        include("${ESP_VISION_ROOT}/cmake/lvgl_bindings.cmake")
    endif()
endmacro()
