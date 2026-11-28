/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0
 */
#include "py/runtime.h"
#include "rfid.h"

static void check_rfid(esp_err_t ret)
{
    if (ret != ESP_OK) {
        mp_raise_msg_varg(&mp_type_OSError, MP_ERROR_TEXT("RFID error: %s"), esp_err_to_name(ret));
    }
}

static mp_obj_t rfid_init(void)
{
    check_rfid(esp_vision_rfid_init());
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(rfid_init_obj, rfid_init);

static mp_obj_t rfid_deinit(void)
{
    esp_vision_rfid_deinit();
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(rfid_deinit_obj, rfid_deinit);

static mp_obj_t rfid_uid(void)
{
    uint8_t uid[10];
    size_t length;
    check_rfid(esp_vision_rfid_uid(uid, &length));
    return length ? mp_obj_new_bytes(uid, length) : mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(rfid_uid_obj, rfid_uid);

static const mp_rom_map_elem_t rfid_globals_table[] = {
    {MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_rfid)},
    {MP_ROM_QSTR(MP_QSTR_init), MP_ROM_PTR(&rfid_init_obj)},
    {MP_ROM_QSTR(MP_QSTR_deinit), MP_ROM_PTR(&rfid_deinit_obj)},
    {MP_ROM_QSTR(MP_QSTR_uid), MP_ROM_PTR(&rfid_uid_obj)},
};
static MP_DEFINE_CONST_DICT(rfid_globals, rfid_globals_table);
const mp_obj_module_t mp_module_rfid = {
    .base = {&mp_type_module},
    .globals = (mp_obj_dict_t *) &rfid_globals,
};
MP_REGISTER_MODULE(MP_QSTR_rfid, mp_module_rfid);
