# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Generate the bindings from the same LVGL headers used by the IDF component.
if(NOT ESP_VISION_BOARD STREQUAL "LABPLUS_LEDONG_MAX_S31")
    message(FATAL_ERROR "The experimental LVGL port currently supports LABPLUS_LEDONG_MAX_S31 only")
endif()
set(ESP_VISION_LV_BINDINGS "${ESP_VISION_ROOT}/lib/lv_binding_micropython")
if(NOT EXISTS "${ESP_VISION_LV_BINDINGS}/pycparser/pycparser/__init__.py")
    message(FATAL_ERROR "Initialize lib/lv_binding_micropython and its pycparser submodule")
endif()
idf_component_get_property(ESP_VISION_LVGL_DIR lvgl__lvgl COMPONENT_DIR)
idf_component_get_property(ESP_VISION_LVGL_LIB lvgl__lvgl COMPONENT_LIB)
set(ESP_VISION_LV_CONF_TEMPLATE "${ESP_VISION_LV_BINDINGS}/lv_conf.h")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${ESP_VISION_LV_CONF_TEMPLATE}")
file(READ "${ESP_VISION_LV_CONF_TEMPLATE}" ESP_VISION_LV_CONF)
foreach(expected IN ITEMS "#define LV_FONT_CUSTOM_DECLARE\n" "#define LV_FONT_DEFAULT &lv_font_montserrat_14")
    string(FIND "${ESP_VISION_LV_CONF}" "${expected}" expected_offset)
    if(expected_offset EQUAL -1)
        message(FATAL_ERROR "LVGL font configuration template changed; update the default font integration")
    endif()
endforeach()
string(REPLACE "#define LV_FONT_CUSTOM_DECLARE\n" "#define LV_FONT_CUSTOM_DECLARE LV_FONT_DECLARE(heiti_22)\n" ESP_VISION_LV_CONF "${ESP_VISION_LV_CONF}")
string(REPLACE "#define LV_FONT_DEFAULT &lv_font_montserrat_14" "#define LV_FONT_DEFAULT &heiti_22" ESP_VISION_LV_CONF "${ESP_VISION_LV_CONF}")
set(LV_CONF_PATH "${CMAKE_BINARY_DIR}/esp_vision_lv_conf.h")
if(EXISTS "${LV_CONF_PATH}")
    file(READ "${LV_CONF_PATH}" ESP_VISION_LV_CONF_EXISTING)
endif()
if(NOT ESP_VISION_LV_CONF_EXISTING STREQUAL ESP_VISION_LV_CONF)
    file(WRITE "${LV_CONF_PATH}" "${ESP_VISION_LV_CONF}")
endif()
include("${ESP_VISION_LV_BINDINGS}/mkrules_usermod.cmake")
file(GLOB_RECURSE ESP_VISION_LVGL_HEADERS CONFIGURE_DEPENDS "${ESP_VISION_LVGL_DIR}/src/*.h")
set(ESP_VISION_LV_MPY "${CMAKE_BINARY_DIR}/esp_vision_lv_mpy.c")
set(ESP_VISION_LV_RAW "${CMAKE_BINARY_DIR}/esp_vision_lv_mpy_raw.c")
if(NOT EXISTS "${ESP_VISION_LV_MPY}")
    file(WRITE "${ESP_VISION_LV_MPY}" "")
endif()
lv_bindings(
    OUTPUT "${ESP_VISION_LV_RAW}"
    INPUT "${ESP_VISION_LVGL_DIR}/lvgl.h"
    DEPENDS ${ESP_VISION_LVGL_HEADERS} "${LV_CONF_PATH}"
    COMPILE_OPTIONS "-I${ESP_VISION_LV_BINDINGS}" "-I${MICROPY_DIR}"
    GEN_OPTIONS -M lvgl -MP lv
    FILTER ${LV_INTERNAL_HEADERS}
)
add_custom_command(OUTPUT "${ESP_VISION_LV_MPY}"
    COMMAND "${Python3_EXECUTABLE}" "${ESP_VISION_ROOT}/tools/prepare_lvgl_bindings.py"
        "${ESP_VISION_LV_RAW}" "${ESP_VISION_LV_MPY}"
    DEPENDS "${ESP_VISION_LV_RAW}" "${ESP_VISION_ROOT}/tools/prepare_lvgl_bindings.py"
    VERBATIM)
set_source_files_properties("${ESP_VISION_LV_MPY}" PROPERTIES GENERATED TRUE)

target_compile_definitions(${ESP_VISION_LVGL_LIB} PUBLIC "LV_CONF_PATH=\"${LV_CONF_PATH}\"")
target_include_directories(${ESP_VISION_LVGL_LIB} PRIVATE
    "${ESP_VISION_LV_BINDINGS}" "${MICROPY_DIR}" "${MICROPY_PORT_DIR}"
    "${MICROPY_BOARD_DIR}" "${CMAKE_BINARY_DIR}")
target_sources(usermod_esp_vision_platform INTERFACE "${ESP_VISION_LV_MPY}"
    "${ESP_VISION_ROOT}/modules/py_lvgl_port.c")
target_include_directories(usermod_esp_vision_platform INTERFACE
    "${ESP_VISION_LV_BINDINGS}" "${ESP_VISION_LVGL_DIR}" "${ESP_VISION_LVGL_DIR}/..")
target_compile_definitions(usermod_esp_vision_platform INTERFACE "LV_CONF_PATH=\"${LV_CONF_PATH}\"")
target_compile_definitions(usermod_esp_vision_platform INTERFACE ESP_VISION_ENABLE_LVGL_EXPERIMENTAL=1)
list(APPEND MICROPY_CPP_INC_EXTRA "${ESP_VISION_LV_BINDINGS}" "${ESP_VISION_LVGL_DIR}" "${ESP_VISION_LVGL_DIR}/..")
list(APPEND MICROPY_CPP_DEF_EXTRA "LV_CONF_PATH=\"${LV_CONF_PATH}\"")
list(APPEND MICROPY_CPP_DEF_EXTRA ESP_VISION_ENABLE_LVGL_EXPERIMENTAL=1)
list(APPEND IDF_COMPONENTS lvgl__lvgl espressif__esp_lvgl_port)
