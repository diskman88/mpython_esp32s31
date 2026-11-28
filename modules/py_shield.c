/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0
 */
#include "py/runtime.h"
#include "shield.h"

static void check_shield(esp_err_t ret)
{
    if (ret != ESP_OK) {
        mp_raise_msg_varg(&mp_type_OSError, MP_ERROR_TEXT("shield error: %s"), esp_err_to_name(ret));
    }
}
static mp_obj_t shield_init(void)
{
    check_shield(esp_vision_shield_init());
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(shield_init_obj, shield_init);
static mp_obj_t shield_deinit(void)
{
    check_shield(esp_vision_shield_close());
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(shield_deinit_obj, shield_deinit);
static mp_obj_t shield_battery(void)
{
    uint16_t mv;
    check_shield(esp_vision_shield_battery(&mv));
    return mp_obj_new_int_from_uint(mv);
}
static MP_DEFINE_CONST_FUN_OBJ_0(shield_battery_obj, shield_battery);
static mp_obj_t shield_motor(mp_obj_t motor, mp_obj_t speed)
{
    int num = mp_obj_get_int(motor), value = mp_obj_get_int(speed);
    if ((num != 1 && num != 2) || value < -100 || value > 100) {
        mp_raise_ValueError(MP_ERROR_TEXT("motor must be 1 or 2; speed must be -100..100"));
    }
    check_shield(esp_vision_shield_motor(num, value));
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_2(shield_motor_obj, shield_motor);
static mp_obj_t shield_power_off(void)
{
    check_shield(esp_vision_shield_power_off());
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(shield_power_off_obj, shield_power_off);
static const mp_rom_map_elem_t shield_globals_table[] = {
    {MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_shield)},
    {MP_ROM_QSTR(MP_QSTR_init), MP_ROM_PTR(&shield_init_obj)},
    {MP_ROM_QSTR(MP_QSTR_deinit), MP_ROM_PTR(&shield_deinit_obj)},
    {MP_ROM_QSTR(MP_QSTR_battery_mv), MP_ROM_PTR(&shield_battery_obj)},
    {MP_ROM_QSTR(MP_QSTR_set_motor), MP_ROM_PTR(&shield_motor_obj)},
    {MP_ROM_QSTR(MP_QSTR_power_off), MP_ROM_PTR(&shield_power_off_obj)},
};
static MP_DEFINE_CONST_DICT(shield_globals, shield_globals_table);
const mp_obj_module_t mp_module_shield = {.base = {&mp_type_module}, .globals = (mp_obj_dict_t *) &shield_globals};
MP_REGISTER_MODULE(MP_QSTR_shield, mp_module_shield);
