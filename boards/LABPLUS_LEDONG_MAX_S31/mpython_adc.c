/* SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0
 */
#include "py/runtime.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"

// Open and close the unit for each conversion so soft resets and failed reads
// cannot strand the hardware or invalidate other channel objects.
static mp_obj_t ledong_adc_read_mv(mp_obj_t pin_in)
{
    int pin = mp_obj_get_int(pin_in);
    adc_unit_t id;
    adc_channel_t channel;
    if (pin < 42 || pin > 47 || adc_oneshot_io_to_channel(pin, &id, &channel) != ESP_OK || id != ADC_UNIT_1) {
        mp_raise_ValueError(MP_ERROR_TEXT("invalid ADC pin"));
    }
    adc_oneshot_unit_handle_t unit = NULL;
    adc_cali_handle_t calibration = NULL;
    adc_oneshot_unit_init_cfg_t unit_cfg = {.unit_id = ADC_UNIT_1};
    adc_oneshot_chan_cfg_t channel_cfg = {.atten = ADC_ATTEN_DB_0, .bitwidth = ADC_BITWIDTH_DEFAULT};
    adc_cali_line_fitting_config_t cali_cfg = {
        .unit_id = ADC_UNIT_1, .atten = ADC_ATTEN_DB_0, .bitwidth = ADC_BITWIDTH_DEFAULT,
    };
    int raw = 0, mv = 0;
    esp_err_t err = adc_oneshot_new_unit(&unit_cfg, &unit);
    if (err == ESP_OK) {
        err = adc_oneshot_config_channel(unit, channel, &channel_cfg);
    }
    if (err == ESP_OK) {
        err = adc_cali_create_scheme_line_fitting(&cali_cfg, &calibration);
    }
    if (err == ESP_OK) {
        err = adc_oneshot_read(unit, channel, &raw);
    }
    if (err == ESP_OK) {
        err = adc_cali_chan_raw_to_voltage(calibration, channel, raw, &mv);
    }
    if (calibration != NULL) {
        esp_err_t cleanup = adc_cali_delete_scheme_line_fitting(calibration);
        if (err == ESP_OK) {
            err = cleanup;
        }
    }
    if (unit != NULL) {
        esp_err_t cleanup = adc_oneshot_del_unit(unit);
        if (err == ESP_OK) {
            err = cleanup;
        }
    }
    if (err != ESP_OK) {
        mp_raise_msg_varg(&mp_type_OSError, MP_ERROR_TEXT("ADC error: %s"), esp_err_to_name(err));
    }
    return mp_obj_new_int(mv);
}
static MP_DEFINE_CONST_FUN_OBJ_1(ledong_adc_read_mv_obj, ledong_adc_read_mv);
static const mp_rom_map_elem_t ledong_adc_globals_table[] = {
    {MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR__ledong_adc)},
    {MP_ROM_QSTR(MP_QSTR_read_mv), MP_ROM_PTR(&ledong_adc_read_mv_obj)},
};
static MP_DEFINE_CONST_DICT(ledong_adc_globals, ledong_adc_globals_table);
const mp_obj_module_t ledong_adc_module = {.base = {&mp_type_module}, .globals = (mp_obj_dict_t *) &ledong_adc_globals};
MP_REGISTER_MODULE(MP_QSTR__ledong_adc, ledong_adc_module);
