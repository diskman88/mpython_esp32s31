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

void esp_vision_labplus_soft_reset(void)
{
#if defined(ESP_VISION_ENABLE_LVGL_EXPERIMENTAL) && ESP_VISION_ENABLE_LVGL_EXPERIMENTAL
    extern void esp_vision_lvgl_soft_reset(void);
    esp_vision_lvgl_soft_reset();
#endif
#if defined(ESP_VISION_ENABLE_STM8_STOP) && ESP_VISION_ENABLE_STM8_STOP
    // Stop motors while the VM and the original I2C instances are still live.
    mp_map_elem_t *stm8 = mp_map_lookup(&MP_STATE_VM(mp_loaded_modules_dict).map,
                                        MP_OBJ_NEW_QSTR(MP_QSTR_stm8), MP_MAP_LOOKUP);
    if (stm8) {
        nlr_buf_t nlr;
        if (nlr_push(&nlr) == 0) {
            mp_call_function_0(mp_load_attr(stm8->value, MP_QSTR__stop_all));
            nlr_pop();
        } else {
            mp_obj_print_exception(&mp_plat_print, MP_OBJ_FROM_PTR(nlr.ret_val));
        }
    }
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
