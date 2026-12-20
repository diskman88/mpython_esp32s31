/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0
 */
#include "py/runtime.h"
#include "extmod/modmachine.h"
#include "boardconfig.h"
#include "rfid.h"

#if !MICROPY_HW_ESP_NEW_I2C_DRIVER
#error "RFID requires the ESP-IDF master bus driver"
#endif

i2c_master_bus_handle_t esp_vision_machine_i2c_borrow(mp_obj_t obj);
void esp_vision_machine_i2c_release(mp_obj_t obj);

typedef struct {
    mp_obj_base_t base;
    mp_obj_t bus;
    esp_vision_rfid_reader_t *reader;
} rfid_obj_t;

static void check_rfid(esp_err_t ret)
{
    if (ret != ESP_OK) {
        mp_raise_msg_varg(&mp_type_OSError, MP_ERROR_TEXT("RFID error: %s"), esp_err_to_name(ret));
    }
}

static void reader_open(rfid_obj_t *self, mp_obj_t bus, mp_int_t address)
{
    if (bus == mp_const_none) {
#ifdef ESP_VISION_RFID_ONBOARD_I2C
        bus = mp_call_function_1(MP_OBJ_FROM_PTR(&machine_i2c_type), MP_OBJ_NEW_SMALL_INT(ESP_VISION_RFID_ONBOARD_I2C));
        if (address == -1) {
            address = ESP_VISION_RFID_ONBOARD_ADDRESS;
        }
#else
        mp_raise_TypeError(MP_ERROR_TEXT("pass a hardware I2C bus"));
#endif
    }
    if (address == -1) {
        address = 0x2f;
    }
    if (address < 0x08 || address > 0x77) {
        mp_raise_ValueError(MP_ERROR_TEXT("invalid I2C address"));
    }
    i2c_master_bus_handle_t handle = esp_vision_machine_i2c_borrow(bus);
    esp_err_t ret = esp_vision_rfid_acquire(handle, address, &self->reader);
    if (ret != ESP_OK) {
        esp_vision_machine_i2c_release(bus);
        check_rfid(ret);
    }
    self->bus = bus;
}

static mp_obj_t reader_make_new(const mp_obj_type_t *type, size_t n_args, size_t n_kw, const mp_obj_t *args)
{
    enum { ARG_i2c, ARG_address };
    static const mp_arg_t allowed[] = {
        { MP_QSTR_i2c, MP_ARG_OBJ, {.u_obj = mp_const_none} },
        { MP_QSTR_address, MP_ARG_OBJ, {.u_obj = mp_const_none} },
    };
    mp_arg_val_t values[MP_ARRAY_SIZE(allowed)];
    mp_arg_parse_all_kw_array(n_args, n_kw, args, MP_ARRAY_SIZE(allowed), allowed, values);
    mp_obj_t addr = values[ARG_address].u_obj;
    mp_int_t address = addr == mp_const_none ? -1 : mp_obj_get_int(addr);
    if (addr != mp_const_none && address < 0) {
        mp_raise_ValueError(MP_ERROR_TEXT("invalid I2C address"));
    }
    rfid_obj_t *self = mp_obj_malloc_with_finaliser(rfid_obj_t, type);
    self->reader = NULL;
    reader_open(self, values[ARG_i2c].u_obj, address);
    return MP_OBJ_FROM_PTR(self);
}

static void reader_close(rfid_obj_t *self)
{
    if (self->reader) {
        esp_vision_rfid_release(self->reader);
        self->reader = NULL;
        esp_vision_machine_i2c_release(self->bus);
        self->bus = MP_OBJ_NULL;
    }
}

static mp_obj_t reader_deinit(mp_obj_t self_in)
{
    reader_close(MP_OBJ_TO_PTR(self_in));
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(reader_deinit_obj, reader_deinit);

static mp_obj_t reader_uid(mp_obj_t self_in)
{
    rfid_obj_t *self = MP_OBJ_TO_PTR(self_in);
    uint8_t uid[10];
    size_t length;
    check_rfid(esp_vision_rfid_uid(self->reader, uid, &length));
    return length ? mp_obj_new_bytes(uid, length) : mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(reader_uid_obj, reader_uid);

static mp_obj_t wallet_call(rfid_obj_t *self, esp_vision_rfid_wallet_op_t op, size_t n_args, const mp_obj_t *args)
{
    bool balance_only = op == RFID_WALLET_BALANCE;
    mp_int_t amount = balance_only ? 0 : mp_obj_get_int(args[3]);
    bool key_b = n_args == (balance_only ? 4 : 5) && mp_obj_is_true(args[n_args - 1]);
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
    esp_err_t ret = esp_vision_rfid_wallet(self->reader, op, uid.buf, uid.len, block, key.buf, key_b, amount, &balance);
    if (ret == ESP_VISION_RFID_WALLET_INSUFFICIENT) {
        mp_raise_msg(&mp_type_ValueError, MP_ERROR_TEXT("insufficient balance"));
    }
    if (ret == ESP_VISION_RFID_WALLET_UNCERTAIN) {
        mp_raise_msg(&mp_type_OSError, MP_ERROR_TEXT("wallet write unverified; read balance before retrying"));
    }
    check_rfid(ret);
    return mp_obj_new_int_from_uint(balance);
}

#define READER_WALLET_METHOD(name, op, count) \
    static mp_obj_t reader_##name(size_t n_args, const mp_obj_t *args) \
    { \
        return wallet_call(MP_OBJ_TO_PTR(args[0]), op, n_args - 1, args + 1); \
    } \
    static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(reader_##name##_obj, count + 1, count + 2, reader_##name)

READER_WALLET_METHOD(wallet_open, RFID_WALLET_OPEN, 4);
READER_WALLET_METHOD(wallet_balance, RFID_WALLET_BALANCE, 3);
READER_WALLET_METHOD(wallet_recharge, RFID_WALLET_RECHARGE, 4);
READER_WALLET_METHOD(wallet_debit, RFID_WALLET_DEBIT, 4);

static const mp_rom_map_elem_t reader_locals_table[] = {
    {MP_ROM_QSTR(MP_QSTR___del__), MP_ROM_PTR(&reader_deinit_obj)},
    {MP_ROM_QSTR(MP_QSTR_deinit), MP_ROM_PTR(&reader_deinit_obj)},
    {MP_ROM_QSTR(MP_QSTR_uid), MP_ROM_PTR(&reader_uid_obj)},
    {MP_ROM_QSTR(MP_QSTR_wallet_open), MP_ROM_PTR(&reader_wallet_open_obj)},
    {MP_ROM_QSTR(MP_QSTR_wallet_balance), MP_ROM_PTR(&reader_wallet_balance_obj)},
    {MP_ROM_QSTR(MP_QSTR_wallet_recharge), MP_ROM_PTR(&reader_wallet_recharge_obj)},
    {MP_ROM_QSTR(MP_QSTR_wallet_debit), MP_ROM_PTR(&reader_wallet_debit_obj)},
};
static MP_DEFINE_CONST_DICT(reader_locals, reader_locals_table);
static MP_DEFINE_CONST_OBJ_TYPE(
    reader_type, MP_QSTR_Reader, MP_TYPE_FLAG_NONE,
    make_new, reader_make_new,
    locals_dict, &reader_locals
);

#ifdef ESP_VISION_RFID_ONBOARD_I2C
// Backward-compatible module functions own one reference to the onboard reader.
static rfid_obj_t onboard = {.base = {&reader_type}};

static mp_obj_t rfid_init(void)
{
    if (!onboard.reader) {
        reader_open(&onboard, mp_const_none, -1);
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(rfid_init_obj, rfid_init);

void esp_vision_rfid_default_deinit(void)
{
    reader_close(&onboard);
}

static mp_obj_t rfid_deinit(void)
{
    esp_vision_rfid_default_deinit();
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(rfid_deinit_obj, rfid_deinit);

static mp_obj_t rfid_uid(void)
{
    return reader_uid(MP_OBJ_FROM_PTR(&onboard));
}
static MP_DEFINE_CONST_FUN_OBJ_0(rfid_uid_obj, rfid_uid);

#define ONBOARD_WALLET_METHOD(name, op, count) \
    static mp_obj_t rfid_##name(size_t n_args, const mp_obj_t *args) \
    { \
        return wallet_call(&onboard, op, n_args, args); \
    } \
    static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(rfid_##name##_obj, count, count + 1, rfid_##name)

ONBOARD_WALLET_METHOD(wallet_open, RFID_WALLET_OPEN, 4);
ONBOARD_WALLET_METHOD(wallet_balance, RFID_WALLET_BALANCE, 3);
ONBOARD_WALLET_METHOD(wallet_recharge, RFID_WALLET_RECHARGE, 4);
ONBOARD_WALLET_METHOD(wallet_debit, RFID_WALLET_DEBIT, 4);
#endif

static const mp_rom_map_elem_t rfid_globals_table[] = {
    {MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_rfid)},
    {MP_ROM_QSTR(MP_QSTR_Reader), MP_ROM_PTR(&reader_type)},
#ifdef ESP_VISION_RFID_ONBOARD_I2C
    {MP_ROM_QSTR(MP_QSTR_init), MP_ROM_PTR(&rfid_init_obj)},
    {MP_ROM_QSTR(MP_QSTR_deinit), MP_ROM_PTR(&rfid_deinit_obj)},
    {MP_ROM_QSTR(MP_QSTR_uid), MP_ROM_PTR(&rfid_uid_obj)},
    {MP_ROM_QSTR(MP_QSTR_wallet_open), MP_ROM_PTR(&rfid_wallet_open_obj)},
    {MP_ROM_QSTR(MP_QSTR_wallet_balance), MP_ROM_PTR(&rfid_wallet_balance_obj)},
    {MP_ROM_QSTR(MP_QSTR_wallet_recharge), MP_ROM_PTR(&rfid_wallet_recharge_obj)},
    {MP_ROM_QSTR(MP_QSTR_wallet_debit), MP_ROM_PTR(&rfid_wallet_debit_obj)},
#endif
};
static MP_DEFINE_CONST_DICT(rfid_globals, rfid_globals_table);
const mp_obj_module_t mp_module_rfid = {
    .base = {&mp_type_module},
    .globals = (mp_obj_dict_t *) &rfid_globals,
};
MP_REGISTER_MODULE(MP_QSTR_rfid, mp_module_rfid);
