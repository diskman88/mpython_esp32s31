/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 *
 * SPDX-License-Identifier: Apache-2.0
 */
#include <string.h>
#include "py/runtime.h"
#include "audio.h"

static void check_audio(esp_err_t ret)
{
    if (ret != ESP_OK) {
        mp_raise_msg_varg(&mp_type_OSError, MP_ERROR_TEXT("audio error: %s"), esp_err_to_name(ret));
    }
}

static mp_obj_t audio_init(mp_obj_t mode_in)
{
    const char *mode = mp_obj_str_get_str(mode_in);
    bool record;
    if (strcmp(mode, "record") == 0) {
        record = true;
    } else if (strcmp(mode, "play") == 0) {
        record = false;
    } else {
        mp_raise_ValueError(MP_ERROR_TEXT("mode must be play or record"));
    }
    check_audio(esp_vision_audio_init(record));
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(audio_init_obj, audio_init);

static mp_obj_t audio_deinit(void)
{
    esp_vision_audio_deinit();
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(audio_deinit_obj, audio_deinit);

static mp_obj_t audio_transfer(mp_obj_t buffer, bool record)
{
    mp_buffer_info_t info;
    mp_get_buffer_raise(buffer, &info, record ? MP_BUFFER_WRITE : MP_BUFFER_READ);
    check_audio(esp_vision_audio_transfer(info.buf, info.len, record));
    return mp_obj_new_int_from_uint(info.len);
}
static mp_obj_t audio_write(mp_obj_t buffer)
{
    return audio_transfer(buffer, false);
}
static mp_obj_t audio_readinto(mp_obj_t buffer)
{
    return audio_transfer(buffer, true);
}
static MP_DEFINE_CONST_FUN_OBJ_1(audio_write_obj, audio_write);
static MP_DEFINE_CONST_FUN_OBJ_1(audio_readinto_obj, audio_readinto);

static mp_obj_t audio_volume(mp_obj_t value)
{
    check_audio(esp_vision_audio_volume(mp_obj_get_int(value)));
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(audio_volume_obj, audio_volume);

static const mp_rom_map_elem_t audio_globals_table[] = {
    {MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_audio)},
    {MP_ROM_QSTR(MP_QSTR_init), MP_ROM_PTR(&audio_init_obj)},
    {MP_ROM_QSTR(MP_QSTR_deinit), MP_ROM_PTR(&audio_deinit_obj)},
    {MP_ROM_QSTR(MP_QSTR_write), MP_ROM_PTR(&audio_write_obj)},
    {MP_ROM_QSTR(MP_QSTR_readinto), MP_ROM_PTR(&audio_readinto_obj)},
    {MP_ROM_QSTR(MP_QSTR_volume), MP_ROM_PTR(&audio_volume_obj)},
};
static MP_DEFINE_CONST_DICT(audio_globals, audio_globals_table);
const mp_obj_module_t mp_module_audio = {
    .base = {&mp_type_module},
    .globals = (mp_obj_dict_t *) &audio_globals,
};
MP_REGISTER_MODULE(MP_QSTR_audio, mp_module_audio);
