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

static mp_obj_t wallet_call(esp_vision_rfid_wallet_op_t op, const mp_obj_t *args,
                            mp_int_t amount, bool key_b)
{
    mp_buffer_info_t uid, key;
    mp_get_buffer_raise(args[0], &uid, MP_BUFFER_READ);
    mp_get_buffer_raise(args[2], &key, MP_BUFFER_READ);
    mp_int_t block = mp_obj_get_int(args[1]);
    if (uid.len < 4 || uid.len > 10 || key.len != 6 ||
            block < 4 || block >= 64 || block % 4 == 3 || amount < 0 || amount > INT32_MAX ||
            ((op == RFID_WALLET_RECHARGE || op == RFID_WALLET_DEBIT) && amount == 0)) {
        mp_raise_ValueError(MP_ERROR_TEXT("invalid wallet UID, block, key or amount"));
    }
    uint32_t balance;
    esp_err_t ret = esp_vision_rfid_wallet(op, uid.buf, uid.len, block, key.buf, key_b, amount, &balance);
    if (ret == ESP_VISION_RFID_WALLET_INSUFFICIENT) {
        mp_raise_msg(&mp_type_ValueError, MP_ERROR_TEXT("insufficient balance"));
    }
    if (ret == ESP_VISION_RFID_WALLET_UNCERTAIN) {
        mp_raise_msg(&mp_type_OSError, MP_ERROR_TEXT("wallet write unverified; read balance before retrying"));
    }
    check_rfid(ret);
    return mp_obj_new_int_from_uint(balance);
}

static mp_obj_t rfid_wallet_open(size_t n_args, const mp_obj_t *args)
{
    return wallet_call(RFID_WALLET_OPEN, args, mp_obj_get_int(args[3]),
                       n_args == 5 && mp_obj_is_true(args[4]));
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(rfid_wallet_open_obj, 4, 5, rfid_wallet_open);

static mp_obj_t rfid_wallet_balance(size_t n_args, const mp_obj_t *args)
{
    return wallet_call(RFID_WALLET_BALANCE, args, 0, n_args == 4 && mp_obj_is_true(args[3]));
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(rfid_wallet_balance_obj, 3, 4, rfid_wallet_balance);

static mp_obj_t rfid_wallet_recharge(size_t n_args, const mp_obj_t *args)
{
    return wallet_call(RFID_WALLET_RECHARGE, args, mp_obj_get_int(args[3]),
                       n_args == 5 && mp_obj_is_true(args[4]));
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(rfid_wallet_recharge_obj, 4, 5, rfid_wallet_recharge);

static mp_obj_t rfid_wallet_debit(size_t n_args, const mp_obj_t *args)
{
    return wallet_call(RFID_WALLET_DEBIT, args, mp_obj_get_int(args[3]),
                       n_args == 5 && mp_obj_is_true(args[4]));
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(rfid_wallet_debit_obj, 4, 5, rfid_wallet_debit);

static const mp_rom_map_elem_t rfid_globals_table[] = {
    {MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_rfid)},
    {MP_ROM_QSTR(MP_QSTR_init), MP_ROM_PTR(&rfid_init_obj)},
    {MP_ROM_QSTR(MP_QSTR_deinit), MP_ROM_PTR(&rfid_deinit_obj)},
    {MP_ROM_QSTR(MP_QSTR_uid), MP_ROM_PTR(&rfid_uid_obj)},
    {MP_ROM_QSTR(MP_QSTR_wallet_open), MP_ROM_PTR(&rfid_wallet_open_obj)},
    {MP_ROM_QSTR(MP_QSTR_wallet_balance), MP_ROM_PTR(&rfid_wallet_balance_obj)},
    {MP_ROM_QSTR(MP_QSTR_wallet_recharge), MP_ROM_PTR(&rfid_wallet_recharge_obj)},
    {MP_ROM_QSTR(MP_QSTR_wallet_debit), MP_ROM_PTR(&rfid_wallet_debit_obj)},
};
static MP_DEFINE_CONST_DICT(rfid_globals, rfid_globals_table);
const mp_obj_module_t mp_module_rfid = {
    .base = {&mp_type_module},
    .globals = (mp_obj_dict_t *) &rfid_globals,
};
MP_REGISTER_MODULE(MP_QSTR_rfid, mp_module_rfid);
