/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0
 */
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "freertos/idf_additions.h"
#include "py/runtime.h"
#include "py/objstr.h"
#include "py/mperrno.h"
#include "esp_opus_enc.h"
#include "esp_opus_dec.h"
#include "esp_muxer.h"
#include "ogg_muxer.h"

/* Codec calls run with their own bounded stack on core 1. S31 PIE-optimized
 * builds require that core; the separate task also protects the VM stack. */
typedef enum { ENC_OPEN, ENC_PROCESS, ENC_CLOSE, DEC_OPEN, DEC_PROCESS, DEC_CLOSE } codec_op_t;
typedef struct {
    codec_op_t op;
    void *handle;
    int rate;
    int channels;
    uint8_t *input;
    size_t input_size;
    uint8_t *output;
    size_t output_size;
    size_t produced;
    int frame_input;
    int frame_output;
    int result;
    SemaphoreHandle_t done;
} codec_job_t;

static void codec_worker(void *arg)
{
    codec_job_t *job = arg;
    switch (job->op) {
    case ENC_OPEN: {
        esp_opus_enc_config_t cfg = ESP_OPUS_ENC_CONFIG_DEFAULT();
        cfg.sample_rate = 16000;
        cfg.channel = job->channels;
        cfg.bits_per_sample = 16;
        cfg.bitrate = 24000;
        cfg.frame_duration = ESP_OPUS_ENC_FRAME_DURATION_60_MS;
        cfg.application_mode = ESP_OPUS_ENC_APPLICATION_VOIP;
        job->result = esp_opus_enc_open(&cfg, sizeof(cfg), &job->handle);
        if (job->result == ESP_AUDIO_ERR_OK) {
            job->result = esp_opus_enc_get_frame_size(job->handle, &job->frame_input, &job->frame_output);
            if (job->result != ESP_AUDIO_ERR_OK) {
                esp_opus_enc_close(job->handle);
                job->handle = NULL;
            }
        }
        break;
    }
    case ENC_PROCESS: {
        esp_audio_enc_in_frame_t in = {.buffer = job->input, .len = job->input_size};
        esp_audio_enc_out_frame_t out = {.buffer = job->output, .len = job->output_size};
        job->result = esp_opus_enc_process(job->handle, &in, &out);
        job->produced = out.encoded_bytes;
        break;
    }
    case ENC_CLOSE:
        esp_opus_enc_close(job->handle);
        job->result = ESP_AUDIO_ERR_OK;
        break;
    case DEC_OPEN: {
        esp_opus_dec_cfg_t cfg = ESP_OPUS_DEC_CONFIG_DEFAULT();
        cfg.sample_rate = job->rate;
        cfg.channel = 1;
        cfg.frame_duration = ESP_OPUS_DEC_FRAME_DURATION_60_MS;
        job->result = esp_opus_dec_open(&cfg, sizeof(cfg), &job->handle);
        break;
    }
    case DEC_PROCESS: {
        esp_audio_dec_in_raw_t in = {.buffer = job->input, .len = job->input_size};
        esp_audio_dec_out_frame_t out = {.buffer = job->output, .len = job->output_size};
        esp_audio_dec_info_t info = {0};
        job->result = esp_opus_dec_decode(job->handle, &in, &out, &info);
        job->produced = out.decoded_size;
        if (job->result == ESP_AUDIO_ERR_OK && in.consumed != job->input_size) {
            job->result = ESP_AUDIO_ERR_FAIL;
        }
        break;
    }
    case DEC_CLOSE:
        job->result = esp_opus_dec_close(job->handle);
        break;
    }
    xSemaphoreGive(job->done);
    vTaskDelete(NULL);
}

static int codec_run(codec_job_t *job)
{
    StaticSemaphore_t storage;
    job->done = xSemaphoreCreateBinaryStatic(&storage);
    if (!job->done || xTaskCreatePinnedToCore(codec_worker, "opus_codec", 24576, job,
                                              tskIDLE_PRIORITY + 3, NULL, 1) != pdPASS) {
        if (job->done) {
            vSemaphoreDelete(job->done);
        }
        return ESP_AUDIO_ERR_MEM_LACK;
    }
    xSemaphoreTake(job->done, portMAX_DELAY);
    vSemaphoreDelete(job->done);
    return job->result;
}

static void codec_check(int result)
{
    if (result != ESP_AUDIO_ERR_OK) {
        mp_raise_msg_varg(&mp_type_OSError, MP_ERROR_TEXT("audio codec error: %d"), result);
    }
}

typedef struct {
    mp_obj_base_t base;
    void *handle;
    int input_size;
    int output_size;
    bool encoder;
} codec_obj_t;

static mp_obj_t encoder_new(const mp_obj_type_t *type, size_t n_args, size_t n_kw, const mp_obj_t *args)
{
    mp_arg_check_num(n_args, n_kw, 0, 1, false);
    int channels = n_args ? mp_obj_get_int(args[0]) : 1;
    if (channels != 1 && channels != 2) {
        mp_raise_ValueError(MP_ERROR_TEXT("Opus channels must be 1 or 2"));
    }
    codec_obj_t *self = mp_obj_malloc_with_finaliser(codec_obj_t, type);
    self->handle = NULL;
    self->encoder = true;
    codec_job_t job = {.op = ENC_OPEN, .channels = channels};
    codec_check(codec_run(&job));
    self->handle = job.handle;
    self->input_size = job.frame_input;
    self->output_size = job.frame_output;
    if (self->input_size != 1920 * channels || self->output_size <= 0 || self->output_size > 8192) {
        codec_job_t close_job = {.op = ENC_CLOSE, .handle = self->handle};
        codec_run(&close_job);
        self->handle = NULL;
        mp_raise_ValueError(MP_ERROR_TEXT("unexpected Opus frame size"));
    }
    return MP_OBJ_FROM_PTR(self);
}

static mp_obj_t decoder_new(const mp_obj_type_t *type, size_t n_args, size_t n_kw, const mp_obj_t *args)
{
    mp_arg_check_num(n_args, n_kw, 0, 1, false);
    int rate = n_args ? mp_obj_get_int(args[0]) : 16000;
    if (rate != 16000 && rate != 24000) {
        mp_raise_ValueError(MP_ERROR_TEXT("Opus rate must be 16000 or 24000"));
    }
    codec_obj_t *self = mp_obj_malloc_with_finaliser(codec_obj_t, type);
    self->handle = NULL;
    self->encoder = false;
    self->output_size = rate * 60 / 1000 * 2;
    codec_job_t job = {.op = DEC_OPEN, .rate = rate};
    codec_check(codec_run(&job));
    self->handle = job.handle;
    return MP_OBJ_FROM_PTR(self);
}

static mp_obj_t codec_process(mp_obj_t self_in, mp_obj_t data_in)
{
    codec_obj_t *self = MP_OBJ_TO_PTR(self_in);
    if (!self->handle) {
        mp_raise_msg(&mp_type_OSError, MP_ERROR_TEXT("audio codec closed"));
    }
    mp_buffer_info_t input;
    mp_get_buffer_raise(data_in, &input, MP_BUFFER_READ);
    if ((self->encoder && input.len != (size_t)self->input_size) ||
            (!self->encoder && (!input.len || input.len > 1275))) {
        mp_raise_ValueError(MP_ERROR_TEXT("invalid Opus frame size"));
    }
    uint8_t *out = m_new(uint8_t, self->output_size);
    codec_job_t job = {.op = self->encoder ? ENC_PROCESS : DEC_PROCESS, .handle = self->handle,
                       .input = input.buf, .input_size = input.len, .output = out, .output_size = self->output_size
                      };
    int ret = codec_run(&job);
    if (ret != ESP_AUDIO_ERR_OK || job.produced > (size_t)self->output_size) {
        m_del(uint8_t, out, self->output_size);
        codec_check(ret != ESP_AUDIO_ERR_OK ? ret : ESP_AUDIO_ERR_FAIL);
    }
    mp_obj_t result = mp_obj_new_bytes(out, job.produced);
    m_del(uint8_t, out, self->output_size);
    return result;
}
static MP_DEFINE_CONST_FUN_OBJ_2(codec_process_obj, codec_process);

static mp_obj_t codec_close(mp_obj_t self_in)
{
    codec_obj_t *self = MP_OBJ_TO_PTR(self_in);
    if (self->handle) {
        codec_job_t job = {.op = self->encoder ? ENC_CLOSE : DEC_CLOSE, .handle = self->handle};
        codec_check(codec_run(&job));
        self->handle = NULL;
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(codec_close_obj, codec_close);
static const mp_rom_map_elem_t codec_locals_table[] = {
    {MP_ROM_QSTR(MP_QSTR_process), MP_ROM_PTR(&codec_process_obj)},
    {MP_ROM_QSTR(MP_QSTR_close), MP_ROM_PTR(&codec_close_obj)},
    {MP_ROM_QSTR(MP_QSTR___del__), MP_ROM_PTR(&codec_close_obj)},
};
static MP_DEFINE_CONST_DICT(codec_locals, codec_locals_table);
MP_DEFINE_CONST_OBJ_TYPE(encoder_type, MP_QSTR_OpusEncoder, MP_TYPE_FLAG_NONE,
                         make_new, encoder_new, locals_dict, &codec_locals);
MP_DEFINE_CONST_OBJ_TYPE(decoder_type, MP_QSTR_OpusDecoder, MP_TYPE_FLAG_NONE,
                         make_new, decoder_new, locals_dict, &codec_locals);

typedef struct {
    mp_obj_base_t base;
    esp_muxer_handle_t handle;
    int stream;
    uint32_t pts;
    uint8_t *data;
    size_t len;
    bool failed;
} ogg_obj_t;

static int ogg_output(esp_muxer_data_info_t *data, void *ctx)
{
    ogg_obj_t *self = ctx;
    if (data->size == 0) {
        return 0;
    }
    if (data->size > 65536 || self->len > 65536 - data->size) {
        self->failed = true;
        return -1;
    }
    uint8_t *p = realloc(self->data, self->len + data->size);
    if (!p && data->size) {
        self->failed = true;
        return -1;
    }
    self->data = p;
    memcpy(self->data + self->len, data->data, data->size);
    self->len += data->size;
    return 0;
}

static mp_obj_t ogg_drain(ogg_obj_t *self)
{
    mp_obj_t result = mp_obj_new_bytes(self->data, self->len);
    free(self->data);
    self->data = NULL;
    self->len = 0;
    return result;
}

static mp_obj_t ogg_new(const mp_obj_type_t *type, size_t n_args, size_t n_kw, const mp_obj_t *args)
{
    mp_arg_check_num(n_args, n_kw, 0, 1, false);
    int channels = n_args ? mp_obj_get_int(args[0]) : 1;
    if (channels != 1 && channels != 2) {
        mp_raise_ValueError(MP_ERROR_TEXT("Opus channels must be 1 or 2"));
    }
    ogg_obj_t *self = mp_obj_malloc_with_finaliser(ogg_obj_t, type);
    self->handle = NULL;
    self->data = NULL;
    self->len = 0;
    self->pts = 0;
    self->failed = false;
    if (ogg_muxer_register() != ESP_MUXER_ERR_OK) {
        mp_raise_OSError(MP_EIO);
    }
    ogg_muxer_config_t cfg = {.base_config = {.muxer_type = ESP_MUXER_TYPE_OGG,
                                              .slice_duration = ESP_MUXER_MAX_SLICE_DURATION,
                                              .data_cb = ogg_output, .ctx = self
                                             }, .page_cache_size = 4096
                             };
    self->handle = esp_muxer_open(&cfg.base_config, sizeof(cfg));
    if (!self->handle) {
        mp_raise_OSError(MP_ENOMEM);
    }
    esp_muxer_audio_stream_info_t info = {.codec = ESP_MUXER_ADEC_OPUS, .channel = channels,
                                          .bits_per_sample = 16, .sample_rate = 16000,
                                          .min_packet_duration = 60
                                         };
    int ret = esp_muxer_add_audio_stream(self->handle, &info, &self->stream);
    if (ret != ESP_MUXER_ERR_OK || self->failed) {
        esp_muxer_close(self->handle);
        self->handle = NULL;
        free(self->data);
        self->data = NULL;
        self->len = 0;
        mp_raise_msg_varg(&mp_type_OSError, MP_ERROR_TEXT("Ogg muxer error: %d"), ret);
    }
    return MP_OBJ_FROM_PTR(self);
}

static mp_obj_t ogg_write(mp_obj_t self_in, mp_obj_t packet_in)
{
    ogg_obj_t *self = MP_OBJ_TO_PTR(self_in);
    if (!self->handle || self->failed || self->pts > UINT32_MAX - 60) {
        mp_raise_OSError(MP_EIO);
    }
    mp_buffer_info_t packet;
    mp_get_buffer_raise(packet_in, &packet, MP_BUFFER_READ);
    if (!packet.len || packet.len > 1275) {
        mp_raise_ValueError(MP_ERROR_TEXT("invalid Opus packet"));
    }
    esp_muxer_audio_packet_t data = {.data = packet.buf, .len = packet.len, .pts = self->pts};
    int ret = esp_muxer_add_audio_packet(self->handle, self->stream, &data);
    if (ret != ESP_MUXER_ERR_OK || self->failed) {
        mp_raise_msg_varg(&mp_type_OSError, MP_ERROR_TEXT("Ogg muxer error: %d"), ret);
    }
    self->pts += 60;
    return ogg_drain(self);
}
static MP_DEFINE_CONST_FUN_OBJ_2(ogg_write_obj, ogg_write);

static mp_obj_t ogg_finish(mp_obj_t self_in)
{
    ogg_obj_t *self = MP_OBJ_TO_PTR(self_in);
    if (!self->handle) {
        mp_raise_OSError(MP_EIO);
    }
    int ret = esp_muxer_close(self->handle);
    self->handle = NULL;
    if (ret != ESP_MUXER_ERR_OK || self->failed) {
        mp_raise_msg_varg(&mp_type_OSError, MP_ERROR_TEXT("Ogg muxer error: %d"), ret);
    }
    return ogg_drain(self);
}
static MP_DEFINE_CONST_FUN_OBJ_1(ogg_finish_obj, ogg_finish);

static mp_obj_t ogg_close(mp_obj_t self_in)
{
    ogg_obj_t *self = MP_OBJ_TO_PTR(self_in);
    if (self->handle) {
        (void)esp_muxer_close(self->handle);
        self->handle = NULL;
    }
    free(self->data);
    self->data = NULL;
    self->len = 0;
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(ogg_close_obj, ogg_close);
static const mp_rom_map_elem_t ogg_locals_table[] = {
    {MP_ROM_QSTR(MP_QSTR_write), MP_ROM_PTR(&ogg_write_obj)},
    {MP_ROM_QSTR(MP_QSTR_finish), MP_ROM_PTR(&ogg_finish_obj)},
    {MP_ROM_QSTR(MP_QSTR_close), MP_ROM_PTR(&ogg_close_obj)},
    {MP_ROM_QSTR(MP_QSTR___del__), MP_ROM_PTR(&ogg_close_obj)},
};
static MP_DEFINE_CONST_DICT(ogg_locals, ogg_locals_table);
MP_DEFINE_CONST_OBJ_TYPE(ogg_type, MP_QSTR_OggOpusWriter, MP_TYPE_FLAG_NONE,
                         make_new, ogg_new, locals_dict, &ogg_locals);
static const mp_rom_map_elem_t module_globals_table[] = {
    {MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR__audio_codec)},
    {MP_ROM_QSTR(MP_QSTR_OpusEncoder), MP_ROM_PTR(&encoder_type)},
    {MP_ROM_QSTR(MP_QSTR_OpusDecoder), MP_ROM_PTR(&decoder_type)},
    {MP_ROM_QSTR(MP_QSTR_OggOpusWriter), MP_ROM_PTR(&ogg_type)},
};
static MP_DEFINE_CONST_DICT(module_globals, module_globals_table);
const mp_obj_module_t mp_module_audio_codec = {.base = {&mp_type_module}, .globals = (mp_obj_dict_t *) &module_globals};
MP_REGISTER_MODULE(MP_QSTR__audio_codec, mp_module_audio_codec);
