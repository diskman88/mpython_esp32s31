/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0
 */
#pragma once

#include "py/stream.h"
#include "extmod/vfs.h"
#include "speech_model.h"

static size_t audio_model_read(void *stream, uint8_t *data, size_t size)
{
    int err = 0;
    mp_uint_t n = mp_stream_read_exactly(*(mp_obj_t *)stream, data, size, &err);
    return err || n == MP_STREAM_ERROR ? SIZE_MAX : n;
}

static uint8_t *audio_model_load(const char *path, size_t size, const uint8_t digest[32])
{
    mp_obj_t args[] = {mp_obj_new_str(path, strlen(path)), MP_OBJ_NEW_QSTR(MP_QSTR_rb)};
    mp_obj_t file = mp_vfs_open(MP_ARRAY_SIZE(args), args, (mp_map_t *)&mp_const_empty_map);
    uint8_t *data = NULL;
    esp_err_t result = esp_vision_speech_model_load(&file, audio_model_read, size, digest, &data);
    mp_stream_close(file);
    if (result == ESP_ERR_NO_MEM) {
        mp_raise_msg(&mp_type_MemoryError, MP_ERROR_TEXT("speech model PSRAM"));
    }
    if (result != ESP_OK) {
        mp_raise_msg_varg(&mp_type_OSError, MP_ERROR_TEXT("%s: %s"), path, esp_err_to_name(result));
    }
    return data;
}
