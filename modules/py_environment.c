/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0
 */
#include "py/runtime.h"
#include "environment.h"

static void check_sensor(esp_err_t ret)
{
    if (ret != ESP_OK) {
        mp_raise_msg_varg(&mp_type_OSError, MP_ERROR_TEXT("sensor error: %s"), esp_err_to_name(ret));
    }
}

static uint8_t sensor_address(size_t n_args, const mp_obj_t *args, int default_address)
{
    int address = n_args ? mp_obj_get_int(args[0]) : default_address;
    if (address < 0 || address > 0x7f) {
        mp_raise_ValueError(MP_ERROR_TEXT("invalid I2C address"));
    }
    return (uint8_t)address;
}

static mp_obj_t imu_init(size_t n_args, const mp_obj_t *args)
{
    check_sensor(esp_vision_imu_init(sensor_address(n_args, args, 0x6b)));
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(imu_init_obj, 0, 1, imu_init);
static mp_obj_t imu_deinit(void)
{
    check_sensor(esp_vision_imu_deinit());
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(imu_deinit_obj, imu_deinit);
static mp_obj_t imu_read(void)
{
    float values[7];
    check_sensor(esp_vision_imu_read(values));
    mp_obj_t result[7];
    for (size_t i = 0; i < 7; i++) {
        result[i] = mp_obj_new_float(values[i]);
    }
    return mp_obj_new_tuple(7, result);
}
static MP_DEFINE_CONST_FUN_OBJ_0(imu_read_obj, imu_read);
static mp_obj_t imu_configure(mp_obj_t gyro_in, mp_obj_t range_in, mp_obj_t value_in)
{
    mp_int_t value = mp_obj_get_int(value_in);
    if (value < 0 || value > 255) {
        mp_raise_ValueError(MP_ERROR_TEXT("invalid IMU configuration"));
    }
    check_sensor(esp_vision_imu_configure(mp_obj_is_true(gyro_in), mp_obj_is_true(range_in), value));
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_3(imu_configure_obj, imu_configure);
static const mp_rom_map_elem_t imu_globals_table[] = {
    {MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_imu)},
    {MP_ROM_QSTR(MP_QSTR_init), MP_ROM_PTR(&imu_init_obj)},
    {MP_ROM_QSTR(MP_QSTR_deinit), MP_ROM_PTR(&imu_deinit_obj)},
    {MP_ROM_QSTR(MP_QSTR_read), MP_ROM_PTR(&imu_read_obj)},
    {MP_ROM_QSTR(MP_QSTR_configure), MP_ROM_PTR(&imu_configure_obj)},
};
static MP_DEFINE_CONST_DICT(imu_globals, imu_globals_table);
const mp_obj_module_t mp_module_imu = {.base = {&mp_type_module}, .globals = (mp_obj_dict_t *) &imu_globals};
MP_REGISTER_MODULE(MP_QSTR_imu, mp_module_imu);

static mp_obj_t barometer_init(size_t n_args, const mp_obj_t *args)
{
    check_sensor(esp_vision_barometer_init(sensor_address(n_args, args, 0x76)));
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(barometer_init_obj, 0, 1, barometer_init);
static mp_obj_t barometer_deinit(void)
{
    check_sensor(esp_vision_barometer_deinit());
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(barometer_deinit_obj, barometer_deinit);
static mp_obj_t barometer_read(void)
{
    float temp, pressure;
    check_sensor(esp_vision_barometer_read(&temp, &pressure));
    mp_obj_t result[] = {mp_obj_new_float(temp), mp_obj_new_float(pressure)};
    return mp_obj_new_tuple(2, result);
}
static MP_DEFINE_CONST_FUN_OBJ_0(barometer_read_obj, barometer_read);
static const mp_rom_map_elem_t barometer_globals_table[] = {
    {MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_barometer)},
    {MP_ROM_QSTR(MP_QSTR_init), MP_ROM_PTR(&barometer_init_obj)},
    {MP_ROM_QSTR(MP_QSTR_deinit), MP_ROM_PTR(&barometer_deinit_obj)},
    {MP_ROM_QSTR(MP_QSTR_read), MP_ROM_PTR(&barometer_read_obj)},
};
static MP_DEFINE_CONST_DICT(barometer_globals, barometer_globals_table);
const mp_obj_module_t mp_module_barometer = {.base = {&mp_type_module}, .globals = (mp_obj_dict_t *) &barometer_globals};
MP_REGISTER_MODULE(MP_QSTR_barometer, mp_module_barometer);

static mp_obj_t magnetometer_init(void)
{
    check_sensor(esp_vision_magnetometer_init());
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(magnetometer_init_obj, magnetometer_init);
static mp_obj_t magnetometer_deinit(void)
{
    check_sensor(esp_vision_magnetometer_deinit());
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(magnetometer_deinit_obj, magnetometer_deinit);
static mp_obj_t magnetometer_read(void)
{
    float values[3];
    check_sensor(esp_vision_magnetometer_read(values));
    mp_obj_t result[3];
    for (size_t i = 0; i < 3; i++) {
        result[i] = mp_obj_new_float(values[i]);
    }
    return mp_obj_new_tuple(3, result);
}
static MP_DEFINE_CONST_FUN_OBJ_0(magnetometer_read_obj, magnetometer_read);
static const mp_rom_map_elem_t magnetometer_globals_table[] = {
    {MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_magnetometer)},
    {MP_ROM_QSTR(MP_QSTR_init), MP_ROM_PTR(&magnetometer_init_obj)},
    {MP_ROM_QSTR(MP_QSTR_deinit), MP_ROM_PTR(&magnetometer_deinit_obj)},
    {MP_ROM_QSTR(MP_QSTR_read), MP_ROM_PTR(&magnetometer_read_obj)},
};
static MP_DEFINE_CONST_DICT(magnetometer_globals, magnetometer_globals_table);
const mp_obj_module_t mp_module_magnetometer = {.base = {&mp_type_module}, .globals = (mp_obj_dict_t *) &magnetometer_globals};
MP_REGISTER_MODULE(MP_QSTR_magnetometer, mp_module_magnetometer);

static mp_obj_t light_init(size_t n_args, const mp_obj_t *args)
{
    mp_int_t gain = n_args ? mp_obj_get_int(args[0]) : 1;
    if (gain < 0 || gain > 4) {
        mp_raise_ValueError(MP_ERROR_TEXT("invalid light gain"));
    }
    check_sensor(esp_vision_light_init(gain));
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(light_init_obj, 0, 1, light_init);
static mp_obj_t light_deinit(void)
{
    check_sensor(esp_vision_light_deinit());
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(light_deinit_obj, light_deinit);
static mp_obj_t light_read(void)
{
    float lux;
    uint32_t raw;
    check_sensor(esp_vision_light_read(&lux, &raw));
    mp_obj_t result[] = {mp_obj_new_float(lux), mp_obj_new_int_from_uint(raw)};
    return mp_obj_new_tuple(2, result);
}
static MP_DEFINE_CONST_FUN_OBJ_0(light_read_obj, light_read);
static const mp_rom_map_elem_t light_globals_table[] = {
    {MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_light)},
    {MP_ROM_QSTR(MP_QSTR_init), MP_ROM_PTR(&light_init_obj)},
    {MP_ROM_QSTR(MP_QSTR_deinit), MP_ROM_PTR(&light_deinit_obj)},
    {MP_ROM_QSTR(MP_QSTR_read), MP_ROM_PTR(&light_read_obj)},
};
static MP_DEFINE_CONST_DICT(light_globals, light_globals_table);
const mp_obj_module_t mp_module_light = {.base = {&mp_type_module}, .globals = (mp_obj_dict_t *) &light_globals};
MP_REGISTER_MODULE(MP_QSTR_light, mp_module_light);
