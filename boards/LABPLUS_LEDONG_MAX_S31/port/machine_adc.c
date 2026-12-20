/* SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0
 */
// Included by extmod/machine_adc.c for the fixed-range Ledong Max ADC.
#include "py/mphal.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"

#define MICROPY_PY_MACHINE_ADC_CLASS_CONSTANTS

struct _machine_adc_obj_t {
    mp_obj_base_t base;
    int pin;
    adc_channel_t channel;
};

static void mp_machine_adc_print(const mp_print_t *print, mp_obj_t self_in, mp_print_kind_t kind)
{
    (void)kind;
    machine_adc_obj_t *self = MP_OBJ_TO_PTR(self_in);
    mp_printf(print, "ADC(Pin(%d))", self->pin);
}

static mp_obj_t mp_machine_adc_make_new(const mp_obj_type_t *type, size_t n_args, size_t n_kw, const mp_obj_t *args)
{
    mp_arg_check_num(n_args, n_kw, 1, 1, false);
    int pin = mp_hal_get_pin_obj(args[0]);
    adc_unit_t id;
    adc_channel_t channel;
    if (pin < 42 || pin > 47 || adc_oneshot_io_to_channel(pin, &id, &channel) != ESP_OK || id != ADC_UNIT_1) {
        mp_raise_ValueError(MP_ERROR_TEXT("invalid ADC pin"));
    }
    machine_adc_obj_t *self = mp_obj_malloc(machine_adc_obj_t, type);
    self->pin = pin;
    self->channel = channel;
    return MP_OBJ_FROM_PTR(self);
}

static void mp_machine_adc_deinit(machine_adc_obj_t *self)
{
    self->pin = -1;
}

// Open and close the unit for each conversion so soft resets and failed reads
// cannot strand the hardware or invalidate other channel objects.
static int ledong_adc_read_mv(machine_adc_obj_t *self)
{
    if (self->pin < 0) {
        mp_raise_ValueError(MP_ERROR_TEXT("ADC is deinitialized"));
    }
    adc_channel_t channel = self->channel;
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
    return mv;
}

static mp_int_t mp_machine_adc_read_uv(machine_adc_obj_t *self)
{
    return ledong_adc_read_mv(self) * 1000;
}

// The S31 comparator code is nonlinear. Scale the calibrated 0-2 V signal.
static mp_int_t ledong_adc_scaled(machine_adc_obj_t *self, int full_scale)
{
    int mv = ledong_adc_read_mv(self);
    return mv <= 0 ? 0 : mv >= 2000 ? full_scale : (mv * full_scale + 1000) / 2000;
}

static mp_int_t mp_machine_adc_read_u16(machine_adc_obj_t *self)
{
    return ledong_adc_scaled(self, 65535);
}

static mp_int_t mp_machine_adc_read(machine_adc_obj_t *self)
{
    return ledong_adc_scaled(self, 4095);
}
