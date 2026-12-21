/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 *
 * SPDX-License-Identifier: Apache-2.0
 */
#include <string.h>
#include <strings.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/stat.h>
#include <math.h>
#include "freertos/FreeRTOS.h"
#include "freertos/event_groups.h"
#include "py/runtime.h"
#include "py/nlr.h"
#include "py/mperrno.h"
#include "py/mpthread.h"
#include "extmod/vfs.h"
#include "esp_audio_simple_player.h"
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wold-style-declaration"
#include "esp_audio_simple_player_advance.h"
#include "esp_gmf_audio_dec.h"
#pragma GCC diagnostic pop
#include "esp_fourcc.h"
#include "py_audio.h"
#include "storage.h"

static bool s_player_active;
static bool s_recorder_open;
static void audio_player_reap(bool force);
#ifdef ESP_VISION_ENABLE_AUDIO_SPEECH
extern const mp_obj_module_t esp_vision_audio_tts_module;
extern const mp_obj_module_t esp_vision_audio_sr_module;
#endif

static void check_audio(esp_err_t ret)
{
    if (ret != ESP_OK) {
        mp_raise_msg_varg(&mp_type_OSError, MP_ERROR_TEXT("audio error: %s"), esp_err_to_name(ret));
    }
}

static mp_obj_t audio_init(mp_obj_t mode_in)
{
    audio_player_reap(false);
    if (esp_vision_audio_tts_busy() || esp_vision_audio_sr_busy() || esp_vision_xiaozhi_audio_busy()) {
        mp_raise_OSError(MP_EBUSY);
    }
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
    audio_player_reap(false);
    if (s_player_active || esp_vision_audio_tts_busy() || esp_vision_audio_sr_busy() || esp_vision_xiaozhi_audio_busy()) {
        mp_raise_OSError(MP_EBUSY);
    }
    esp_vision_audio_deinit();
    s_recorder_open = false;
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

static mp_obj_t audio_recorder_init(size_t n_args, const mp_obj_t *args)
{
    (void)n_args;
    (void)args;
    audio_player_reap(false);
    if (esp_vision_audio_tts_busy() || esp_vision_audio_sr_busy() || esp_vision_xiaozhi_audio_busy()) {
        mp_raise_OSError(MP_EBUSY);
    }
    if (!s_recorder_open) {
        check_audio(esp_vision_audio_init(true));
        s_recorder_open = true;
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(audio_recorder_init_obj, 0, 1, audio_recorder_init);

static mp_obj_t audio_recorder_deinit(void)
{
    if (s_recorder_open) {
        esp_vision_audio_deinit();
        s_recorder_open = false;
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(audio_recorder_deinit_obj, audio_recorder_deinit);

static mp_obj_t audio_loudness(void)
{
    audio_player_reap(false);
    if (esp_vision_audio_tts_busy() || esp_vision_audio_sr_busy() || esp_vision_xiaozhi_audio_busy()) {
        mp_raise_OSError(MP_EBUSY);
    }
    bool temporary = !s_recorder_open;
    if (temporary) {
        check_audio(esp_vision_audio_init(true));
    }
    int16_t samples[100];
    esp_err_t result = esp_vision_audio_transfer(samples, sizeof(samples), true);
    if (temporary) {
        esp_vision_audio_deinit();
    }
    check_audio(result);
    double energy = 0;
    for (size_t i = 0; i < MP_ARRAY_SIZE(samples); i++) {
        double sample = samples[i];
        energy += sample * sample;
    }
    double rms = sqrt(energy / MP_ARRAY_SIZE(samples));
    int level = rms > 0 ? (int)(20 * log10(rms * 5)) : 0;
    return MP_OBJ_NEW_SMALL_INT(level < 0 ? 0 : level);
}
static MP_DEFINE_CONST_FUN_OBJ_0(audio_loudness_obj, audio_loudness);

static mp_obj_t audio_loudness_stop(void)
{
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(audio_loudness_stop_obj, audio_loudness_stop);

static mp_obj_t audio_record(size_t n_args, const mp_obj_t *pos_args, mp_map_t *kw_args)
{
    audio_player_reap(false);
    enum { ARG_file_name, ARG_record_time, ARG_bits_per_sample, ARG_channels, ARG_sampleRate };
    static const mp_arg_t allowed[] = {
        {MP_QSTR_file_name, MP_ARG_REQUIRED | MP_ARG_OBJ},
        {MP_QSTR_record_time, MP_ARG_OBJ, {.u_obj = MP_OBJ_NEW_SMALL_INT(5)}},
        {MP_QSTR_bits_per_sample, MP_ARG_OBJ, {.u_obj = MP_OBJ_NEW_SMALL_INT(16)}},
        {MP_QSTR_channels, MP_ARG_OBJ, {.u_obj = MP_OBJ_NEW_SMALL_INT(1)}},
        {MP_QSTR_sampleRate, MP_ARG_OBJ, {.u_obj = MP_OBJ_NEW_SMALL_INT(16000)}},
    };
    mp_arg_val_t values[MP_ARRAY_SIZE(allowed)];
    mp_arg_parse_all(n_args, pos_args, kw_args, MP_ARRAY_SIZE(allowed), allowed, values);
    mp_obj_t module = mp_import_name(MP_QSTR__audiofile, mp_const_none, MP_OBJ_NEW_SMALL_INT(0));
    mp_obj_t function = mp_load_attr(module, MP_QSTR__record);
    mp_obj_t args[] = {values[0].u_obj, values[1].u_obj, values[2].u_obj,
                       values[3].u_obj, values[4].u_obj, mp_obj_new_bool(s_recorder_open)
                      };
    return mp_call_function_n_kw(function, MP_ARRAY_SIZE(args), 0, args);
}
static MP_DEFINE_CONST_FUN_OBJ_KW(audio_record_obj, 0, audio_record);

enum { PLAYER_TERMINAL = 1 };
typedef struct {
    esp_asp_handle_t player;
    EventGroupHandle_t events;
    esp_vision_storage_volume_t volume;
    bool local;
    bool ogg_opus;
    bool started;
    volatile esp_asp_state_t state;
    char uri[512];
} audio_player_t;
static audio_player_t *s_player;
static esp_asp_state_t s_player_state = ESP_ASP_STATE_NONE;
static int s_player_volume = 80;
static bool s_player_ready;

int esp_vision_audio_output_volume(void)
{
    return s_player_volume;
}

static mp_obj_t audio_player_reap_scheduled(mp_obj_t unused)
{
    (void)unused;
    audio_player_reap(false);
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(audio_player_reap_scheduled_obj, audio_player_reap_scheduled);

static void audio_player_reap(bool force)
{
    audio_player_t *session = s_player;
    if (!session || (!force && !(xEventGroupGetBits(session->events) & PLAYER_TERMINAL))) {
        return;
    }
    if (force && session->started && !(xEventGroupGetBits(session->events) & PLAYER_TERMINAL)) {
        if (esp_audio_simple_player_stop(session->player) != ESP_GMF_ERR_OK) {
            return;
        }
        xEventGroupWaitBits(session->events, PLAYER_TERMINAL, pdFALSE, pdFALSE, portMAX_DELAY);
    }
    s_player = NULL;
    if (session->player) {
        (void)esp_audio_simple_player_destroy(session->player);
    }
    s_player_state = session->state;
    vEventGroupDelete(session->events);
    if (session->started && session->state != ESP_ASP_STATE_ERROR) {
        esp_vision_audio_player_idle();
    } else {
        esp_vision_audio_deinit();
    }
    s_player_active = false;
    if (session->local && !esp_vision_msc_writer_vfs_finish(session->volume)) {
        s_player_state = ESP_ASP_STATE_ERROR;
    }
    free(session);
}

void esp_vision_audio_reap_completed(void)
{
    audio_player_reap(false);
}

bool esp_vision_audio_python_reset(void)
{
#ifdef ESP_VISION_ENABLE_XIAOZHI
    (void)esp_vision_xiaozhi_reset();
#endif
#ifdef ESP_VISION_ENABLE_AUDIO_SPEECH
    esp_vision_audio_sr_reset();
    esp_vision_audio_tts_reset();
#endif
    audio_player_reap(true);
    if (s_player) {
        return false;
    }
    s_recorder_open = false;
    s_player_state = ESP_ASP_STATE_NONE;
    s_player_ready = false;
    return !esp_vision_xiaozhi_audio_busy();
}

static int audio_player_output(uint8_t *data, int size, void *ctx)
{
    audio_player_t *session = ctx;
    if (size <= 0 || esp_vision_audio_transfer(data, size, false) != ESP_OK) {
        session->state = ESP_ASP_STATE_ERROR;
        xEventGroupSetBits(session->events, PLAYER_TERMINAL);
        mp_sched_schedule(MP_OBJ_FROM_PTR(&audio_player_reap_scheduled_obj), mp_const_none);
        return -1;
    }
    return 0;
}

static int audio_player_event(esp_asp_event_pkt_t *event, void *ctx)
{
    if (event->type == ESP_ASP_EVENT_TYPE_STATE && event->payload &&
            event->payload_size == sizeof(esp_asp_state_t)) {
        audio_player_t *session = ctx;
        session->state = *(esp_asp_state_t *)event->payload;
        if (session->state == ESP_ASP_STATE_FINISHED || session->state == ESP_ASP_STATE_ERROR ||
                session->state == ESP_ASP_STATE_STOPPED) {
            xEventGroupSetBits(session->events, PLAYER_TERMINAL);
            mp_sched_schedule(MP_OBJ_FROM_PTR(&audio_player_reap_scheduled_obj), mp_const_none);
        }
    }
    return 0;
}

static int audio_player_prepare(esp_asp_handle_t player, void *ctx)
{
    if (!*(bool *)ctx) {
        return ESP_GMF_ERR_OK;
    }
    esp_gmf_pipeline_handle_t pipeline = NULL;
    esp_gmf_element_handle_t decoder = NULL;
    int ret = esp_audio_simple_player_get_pipeline(player, &pipeline);
    if (ret != ESP_GMF_ERR_OK) {
        return ret;
    }
    ret = esp_gmf_pipeline_get_el_by_name(pipeline, "aud_dec", &decoder);
    if (ret != ESP_GMF_ERR_OK) {
        return ret;
    }
    esp_gmf_info_sound_t info = {.format_id = ESP_FOURCC_OGG, .sample_rates = 16000,
                                 .channels = 1, .bits = 16
                                };
    return esp_gmf_audio_dec_reconfig_by_sound_info(decoder, &info);
}

/* The simple player needs the Ogg stream properties before its decoder sees
 * the first packet.  Recordings may use either conventional extension. */
static bool audio_is_ogg_opus_uri(const char *uri)
{
    const char *end = uri + strlen(uri);
    const char *query = strpbrk(uri, "?#");
    if (query) {
        end = query;
    }
    size_t length = end - uri;
    return (length >= 4 && strncasecmp(end - 4, ".ogg", 4) == 0) ||
           (length >= 5 && strncasecmp(end - 5, ".opus", 5) == 0);
}

/* The session retains the storage lease until the GMF task has stopped. */
static mp_obj_t audio_play(mp_obj_t source_in)
{
    audio_player_reap(false);
    if (esp_vision_audio_tts_busy() || esp_vision_audio_sr_busy() || esp_vision_xiaozhi_audio_busy()) {
        mp_raise_OSError(MP_EBUSY);
    }
    if (!s_player_ready) {
        mp_raise_msg(&mp_type_RuntimeError, MP_ERROR_TEXT("player not initialized"));
    }
    if (s_player) {
        mp_raise_OSError(MP_EBUSY);
    }
    const char *source = mp_obj_str_get_str(source_in);
    char uri[512];
    char full_path[512];
    bool local = false;
    esp_vision_storage_volume_t volume = ESP_VISION_STORAGE_VOLUME_FLASH;
    if (strncmp(source, "https://", 8) == 0 || strncmp(source, "http://", 7) == 0) {
        if (strlen(source) >= sizeof(uri)) {
            mp_raise_ValueError(MP_ERROR_TEXT("audio URI too long"));
        }
        strcpy(uri, source);
    } else {
        if (strncmp(source, "file://", 7) == 0) {
            source += 7;
            if (source[0] != '/') {
                int len = snprintf(full_path, sizeof(full_path), "/%s", source);
                if (len < 0 || (size_t)len >= sizeof(full_path)) {
                    mp_raise_ValueError(MP_ERROR_TEXT("audio path too long"));
                }
                source = full_path;
            }
        }
        if (strstr(source, "..") != NULL) {
            mp_raise_ValueError(MP_ERROR_TEXT("invalid audio path"));
        }
        if (source[0] != '/') {
            const char *cwd = mp_obj_str_get_str(mp_vfs_getcwd());
            int len = snprintf(full_path, sizeof(full_path), "%s%s%s", cwd,
                               strcmp(cwd, "/") == 0 ? "" : "/", source);
            if (len < 0 || (size_t)len >= sizeof(full_path)) {
                mp_raise_ValueError(MP_ERROR_TEXT("audio path too long"));
            }
            source = full_path;
        }
        const char *prefix = "/flash";
        if (strncmp(source, "/sdcard/", 8) == 0) {
            volume = ESP_VISION_STORAGE_VOLUME_SD;
            prefix = "";
        } else if (strncmp(source, "/flash/", 7) == 0) {
            prefix = "";
        }
        int len = snprintf(uri, sizeof(uri), "file:/%s%s", prefix, source);
        if (len < 0 || (size_t)len >= sizeof(uri)) {
            mp_raise_ValueError(MP_ERROR_TEXT("audio path too long"));
        }
        local = true;
    }
    if (local && !esp_vision_msc_writer_vfs_begin(volume, false)) {
        mp_raise_OSError(MP_EBUSY);
    }
    if (local) {
        struct stat info;
        if (stat(uri + 6, &info) != 0 || !S_ISREG(info.st_mode)) {
            (void)esp_vision_msc_writer_vfs_finish(volume);
            mp_raise_OSError(MP_ENOENT);
        }
    }
    esp_err_t audio_result = esp_vision_audio_init(false);
    if (audio_result != ESP_OK) {
        if (local) {
            (void)esp_vision_msc_writer_vfs_finish(volume);
        }
        check_audio(audio_result);
    }
    audio_player_t *session = calloc(1, sizeof(*session));
    if (!session) {
        esp_vision_audio_deinit();
        if (local) {
            (void)esp_vision_msc_writer_vfs_finish(volume);
        }
        mp_raise_msg(&mp_type_MemoryError, MP_ERROR_TEXT("audio player"));
    }
    session->events = xEventGroupCreate();
    if (!session->events) {
        free(session);
        esp_vision_audio_deinit();
        if (local) {
            (void)esp_vision_msc_writer_vfs_finish(volume);
        }
        mp_raise_msg(&mp_type_MemoryError, MP_ERROR_TEXT("audio player events"));
    }
    session->local = local;
    session->volume = volume;
    strcpy(session->uri, uri);
    session->ogg_opus = audio_is_ogg_opus_uri(source);
    esp_asp_cfg_t cfg = {.out = {.cb = audio_player_output, .user_ctx = session},
                         .task_prio = 5, .task_stack = 24576, .task_core = 1,
                         .prev = audio_player_prepare, .prev_ctx = &session->ogg_opus
                        };
    s_player = session;
    s_player_active = true;
    int ret = esp_vision_audio_volume(s_player_volume);
    if (ret == ESP_OK) {
        ret = esp_audio_simple_player_new(&cfg, &session->player);
    }
    if (ret == ESP_GMF_ERR_OK) {
        ret = esp_audio_simple_player_set_event(session->player, audio_player_event, session);
    }
    if (ret == ESP_GMF_ERR_OK) {
        ret = esp_audio_simple_player_run(session->player, session->uri, NULL);
        session->started = ret == ESP_GMF_ERR_OK;
    }
    if (ret != ESP_GMF_ERR_OK) {
        session->state = ESP_ASP_STATE_ERROR;
        audio_player_reap(true);
        mp_raise_msg_varg(&mp_type_OSError, MP_ERROR_TEXT("audio playback error: %d"), ret);
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(audio_play_obj, audio_play);

static mp_obj_t audio_player_init(size_t n_args, const mp_obj_t *args)
{
    (void)n_args;
    (void)args;
    audio_player_reap(false);
    s_player_ready = true;
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(audio_player_init_obj, 0, 1, audio_player_init);

static mp_obj_t audio_player_deinit(void)
{
    audio_player_reap(false);
    if (s_player) {
        return mp_const_none;
    }
    esp_vision_audio_release_idle();
    s_player_state = ESP_ASP_STATE_NONE;
    s_player_ready = false;
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(audio_player_deinit_obj, audio_player_deinit);

static mp_obj_t audio_stop(void)
{
    audio_player_reap(true);
    if (s_player) {
        mp_raise_OSError(MP_EIO);
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(audio_stop_obj, audio_stop);

static mp_obj_t audio_pause(void)
{
    audio_player_reap(false);
    if (s_player && s_player->state == ESP_ASP_STATE_RUNNING &&
            esp_audio_simple_player_pause(s_player->player) != ESP_GMF_ERR_OK) {
        mp_raise_OSError(MP_EIO);
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(audio_pause_obj, audio_pause);

static mp_obj_t audio_resume(void)
{
    audio_player_reap(false);
    if (s_player && s_player->state == ESP_ASP_STATE_PAUSED &&
            esp_audio_simple_player_resume(s_player->player) != ESP_GMF_ERR_OK) {
        mp_raise_OSError(MP_EIO);
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(audio_resume_obj, audio_resume);

static mp_obj_t audio_player_status(void)
{
    audio_player_reap(false);
    return MP_OBJ_NEW_SMALL_INT(s_player ? s_player->state : s_player_state);
}
static MP_DEFINE_CONST_FUN_OBJ_0(audio_player_status_obj, audio_player_status);

static mp_obj_t audio_set_volume(mp_obj_t value)
{
    int volume = mp_obj_get_int(value);
    s_player_volume = volume < 0 ? 0 : volume > 100 ? 100 : volume;
    audio_player_reap(false);
    if (s_player) {
        check_audio(esp_vision_audio_volume(s_player_volume));
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(audio_set_volume_obj, audio_set_volume);

static const mp_rom_map_elem_t audio_globals_table[] = {
    {MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_audio)},
    {MP_ROM_QSTR(MP_QSTR_init), MP_ROM_PTR(&audio_init_obj)},
    {MP_ROM_QSTR(MP_QSTR_deinit), MP_ROM_PTR(&audio_deinit_obj)},
    {MP_ROM_QSTR(MP_QSTR_write), MP_ROM_PTR(&audio_write_obj)},
    {MP_ROM_QSTR(MP_QSTR_readinto), MP_ROM_PTR(&audio_readinto_obj)},
    {MP_ROM_QSTR(MP_QSTR_volume), MP_ROM_PTR(&audio_volume_obj)},
    {MP_ROM_QSTR(MP_QSTR_play), MP_ROM_PTR(&audio_play_obj)},
    {MP_ROM_QSTR(MP_QSTR_record), MP_ROM_PTR(&audio_record_obj)},
    {MP_ROM_QSTR(MP_QSTR_recorder_init), MP_ROM_PTR(&audio_recorder_init_obj)},
    {MP_ROM_QSTR(MP_QSTR_recorder_deinit), MP_ROM_PTR(&audio_recorder_deinit_obj)},
    {MP_ROM_QSTR(MP_QSTR_loudness), MP_ROM_PTR(&audio_loudness_obj)},
    {MP_ROM_QSTR(MP_QSTR_loudness_stop), MP_ROM_PTR(&audio_loudness_stop_obj)},
    {MP_ROM_QSTR(MP_QSTR_player_init), MP_ROM_PTR(&audio_player_init_obj)},
    {MP_ROM_QSTR(MP_QSTR_player_deinit), MP_ROM_PTR(&audio_player_deinit_obj)},
    {MP_ROM_QSTR(MP_QSTR_player_status), MP_ROM_PTR(&audio_player_status_obj)},
    {MP_ROM_QSTR(MP_QSTR_pause), MP_ROM_PTR(&audio_pause_obj)},
    {MP_ROM_QSTR(MP_QSTR_resume), MP_ROM_PTR(&audio_resume_obj)},
    {MP_ROM_QSTR(MP_QSTR_stop), MP_ROM_PTR(&audio_stop_obj)},
    {MP_ROM_QSTR(MP_QSTR_set_volume), MP_ROM_PTR(&audio_set_volume_obj)},
#ifdef ESP_VISION_ENABLE_AUDIO_SPEECH
    {MP_ROM_QSTR(MP_QSTR_tts), MP_ROM_PTR(&esp_vision_audio_tts_module)},
    {MP_ROM_QSTR(MP_QSTR_sr), MP_ROM_PTR(&esp_vision_audio_sr_module)},
#endif
};
static MP_DEFINE_CONST_DICT(audio_globals, audio_globals_table);
const mp_obj_module_t mp_module_audio = {
    .base = {&mp_type_module},
    .globals = (mp_obj_dict_t *) &audio_globals,
};
MP_REGISTER_MODULE(MP_QSTR_audio, mp_module_audio);
