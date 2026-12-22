/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 *
 * SPDX-License-Identifier: Apache-2.0
 */

#include "py/runtime.h"
#include "py/nlr.h"
#include "boardconfig.h"

#if defined(ESP_VISION_ENABLE_AUDIO) && ESP_VISION_ENABLE_AUDIO
void esp_vision_audio_deinit(void);
bool esp_vision_audio_python_reset(void);
#endif
#ifdef ESP_VISION_RFID_ONBOARD_I2C
void esp_vision_rfid_default_deinit(void);
#endif

#if ESP_VISION_ENABLE_STM8_STOP || ESP_VISION_ENABLE_MICROBIT_SHIELD_STOP || ESP_VISION_ENABLE_R1_STOP
static void stop_loaded_motor(qstr motor_module, qstr stop_method)
{
    // Stop motors while the VM and the original I2C instances are still live.
    mp_map_elem_t *controller = mp_map_lookup(&MP_STATE_VM(mp_loaded_modules_dict).map,
                                              MP_OBJ_NEW_QSTR(motor_module), MP_MAP_LOOKUP);
    if (controller) {
        nlr_buf_t nlr;
        if (nlr_push(&nlr) == 0) {
            mp_call_function_0(mp_load_attr(controller->value, stop_method));
            nlr_pop();
        } else {
            mp_obj_print_exception(&mp_plat_print, MP_OBJ_FROM_PTR(nlr.ret_val));
        }
    }
}
#endif

void esp_vision_labplus_soft_reset(void)
{
#ifdef ESP_VISION_IR_RX_GPIO
    extern void esp_vision_ir_edges_stop(void);
    esp_vision_ir_edges_stop();
#endif
#if defined(ESP_VISION_ENABLE_LVGL_EXPERIMENTAL) && ESP_VISION_ENABLE_LVGL_EXPERIMENTAL
    extern void esp_vision_lvgl_soft_reset(void);
    esp_vision_lvgl_soft_reset();
#endif
#if ESP_VISION_ENABLE_STM8_STOP
    stop_loaded_motor(MP_QSTR_stm8, MP_QSTR__stop_all);
#endif
#if ESP_VISION_ENABLE_MICROBIT_SHIELD_STOP
    stop_loaded_motor(MP_QSTR_microbit_shield, MP_QSTR_deinit);
#endif
#if ESP_VISION_ENABLE_R1_STOP
    stop_loaded_motor(MP_QSTR_labplus_R1, MP_QSTR_deinit);
#endif
#ifdef ESP_VISION_RFID_ONBOARD_I2C
    esp_vision_rfid_default_deinit();
#endif
#if defined(ESP_VISION_ENABLE_AUDIO) && ESP_VISION_ENABLE_AUDIO
    if (esp_vision_audio_python_reset()) {
        esp_vision_audio_deinit();
    }
#endif
}
