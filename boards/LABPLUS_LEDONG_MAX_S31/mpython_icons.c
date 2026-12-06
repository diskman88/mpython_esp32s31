/* SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0
 */
#include <stdint.h>
#include <string.h>
#include "py/runtime.h"

extern const uint8_t ledong_icons_start[];
extern const uint8_t ledong_icons_end[];

static uint32_t read_le32(const uint8_t *p)
{
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

static mp_obj_t ledong_icon_png(mp_obj_t id_in)
{
    mp_int_t id = mp_obj_get_int(id_in);
    size_t size = (uintptr_t)ledong_icons_end - (uintptr_t)ledong_icons_start;
    const uint8_t *data = ledong_icons_start;
    if (size < 8 || memcmp(data, "EVIC", 4) != 0) {
        mp_raise_ValueError(MP_ERROR_TEXT("invalid icon archive"));
    }
    uint32_t count = read_le32(data + 4);
    if (count > (size - 8) / 8) {
        mp_raise_ValueError(MP_ERROR_TEXT("invalid icon archive"));
    }
    if (id < 0 || (mp_uint_t)id >= count) {
        return mp_const_none;
    }
    size_t base = 8 + count * 8;
    const uint8_t *entry = data + 8 + (size_t)id * 8;
    uint32_t offset = read_le32(entry);
    uint32_t length = read_le32(entry + 4);
    if (offset > size - base || length > size - base - offset) {
        mp_raise_ValueError(MP_ERROR_TEXT("invalid icon archive"));
    }
    return mp_obj_new_bytes(data + base + offset, length);
}
static MP_DEFINE_CONST_FUN_OBJ_1(ledong_icon_png_obj, ledong_icon_png);
static const mp_rom_map_elem_t ledong_icon_globals_table[] = {
    {MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR__ledong_icons)},
    {MP_ROM_QSTR(MP_QSTR_png), MP_ROM_PTR(&ledong_icon_png_obj)},
};
static MP_DEFINE_CONST_DICT(ledong_icon_globals, ledong_icon_globals_table);
const mp_obj_module_t ledong_icons_module = {.base = {&mp_type_module}, .globals = (mp_obj_dict_t *) &ledong_icon_globals};
MP_REGISTER_MODULE(MP_QSTR__ledong_icons, ledong_icons_module);
