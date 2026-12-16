/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdatomic.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/semphr.h"
#include "freertos/idf_additions.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_mn_models.h"
#include "esp_mn_speech_commands.h"
#include "esp_wn_models.h"
#include "model_path.h"
#include "py/runtime.h"
#include "py/mperrno.h"
#include "audio.h"
#include "py_audio_model.h"

#define SR_MODEL_SIZE 2972489
static const uint8_t sr_model_sha256[32] = {
    0xce, 0xc3, 0x84, 0xf8, 0x5b, 0xe3, 0xca, 0x16, 0xaf, 0x10, 0x8b, 0x4a, 0x69, 0x59, 0x6b, 0x04,
    0x8f, 0xec, 0x3d, 0x54, 0x8e, 0x17, 0xda, 0x9c, 0xf2, 0xa0, 0xdf, 0x63, 0x39, 0x63, 0xb5, 0xc9,
};

MP_REGISTER_ROOT_POINTER(mp_obj_t audio_sr_callbacks);
static _Atomic bool s_running;
static _Atomic bool s_task_done = true;
static _Atomic bool s_stop;
static _Atomic bool s_wakeup;
static _Atomic int s_latest_id;
static _Atomic unsigned int s_generation;
static SemaphoreHandle_t s_lock;
static const esp_wn_iface_t *s_wn;
static esp_mn_iface_t *s_mn;
static model_iface_data_t *s_wn_data;
static model_iface_data_t *s_mn_data;
static srmodel_list_t *s_models;
static uint8_t *s_model_data;
static int s_timeout;
static bool s_pending_clear;
static int16_t *s_prompt;
static size_t s_prompt_samples;
bool esp_vision_audio_tts_busy(void);
bool esp_vision_xiaozhi_audio_busy(void);
void esp_vision_audio_tts_ensure(void);
esp_err_t esp_vision_audio_render_prompt(const char *text, int16_t **pcm, size_t *samples);
void esp_vision_audio_tts_reset(void);
int esp_vision_audio_output_volume(void);
void esp_vision_audio_reap_completed(void);
void esp_vision_audio_sr_reset(void);

bool esp_vision_audio_sr_busy(void)
{
    return s_running;
}

static mp_obj_t sr_callback_dispatch(mp_obj_t packed_in)
{
    unsigned int packed = mp_obj_get_int(packed_in);
    unsigned int generation = packed >> 15;
    if (generation != s_generation || !s_running) {
        return mp_const_none;
    }
    mp_obj_t id = MP_OBJ_NEW_SMALL_INT(packed & 0x7fff);
    mp_obj_t callbacks = MP_STATE_PORT(audio_sr_callbacks);
    if (callbacks != MP_OBJ_NULL && callbacks != mp_const_none) {
        mp_map_elem_t *entry = mp_map_lookup(mp_obj_dict_get_map(callbacks), id, MP_MAP_LOOKUP);
        if (entry) {
            mp_call_function_0(entry->value);
        }
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(sr_callback_dispatch_obj, sr_callback_dispatch);

typedef struct {
    SemaphoreHandle_t ready;
    esp_err_t result;
} sr_init_job_t;

static void sr_release_models(void)
{
    if (s_mn_data) {
        (void)esp_mn_commands_free();
        s_mn->destroy(s_mn_data);
        s_mn_data = NULL;
    }
    if (s_wn_data) {
        s_wn->destroy(s_wn_data);
        s_wn_data = NULL;
    }
    if (s_models) {
        esp_srmodel_deinit(s_models);
        s_models = NULL;
    }
    free(s_model_data);
    s_model_data = NULL;
    s_wn = NULL;
    s_mn = NULL;
    free(s_prompt);
    s_prompt = NULL;
}

static void sr_worker(void *arg)
{
    sr_init_job_t *job = arg;
    int16_t *wn_buffer = NULL;
    int16_t *mn_buffer = NULL;
    s_models = srmodel_load(s_model_data);
    if (!s_models) {
        job->result = ESP_FAIL;
        goto init_failed;
    }
    char *wn_name = esp_srmodel_filter(s_models, ESP_WN_PREFIX, "hiesp");
    char *mn_name = esp_srmodel_filter(s_models, ESP_MN_PREFIX, ESP_MN_CHINESE);
    s_wn = wn_name ? esp_wn_handle_from_name(wn_name) : NULL;
    s_mn = mn_name ? esp_mn_handle_from_name(mn_name) : NULL;
    if (!s_wn || !s_mn || !(s_wn_data = s_wn->create(wn_name, DET_MODE_95)) ||
            !(s_mn_data = s_mn->create(mn_name, s_timeout))) {
        job->result = ESP_FAIL;
        goto init_failed;
    }
    int wn_size = s_wn->get_samp_chunksize(s_wn_data);
    int mn_size = s_mn->get_samp_chunksize(s_mn_data);
    if (wn_size <= 0 || wn_size > 4096 || mn_size <= 0 || mn_size > 4096 ||
            s_wn->get_samp_rate(s_wn_data) != 16000 || s_mn->get_samp_rate(s_mn_data) != 16000 ||
            esp_mn_commands_alloc(s_mn, s_mn_data) != ESP_OK) {
        job->result = ESP_FAIL;
        goto init_failed;
    }
    wn_buffer = malloc(wn_size * sizeof(int16_t));
    mn_buffer = malloc(mn_size * sizeof(int16_t));
    if (!wn_buffer || !mn_buffer) {
        job->result = ESP_ERR_NO_MEM;
        goto init_failed;
    }
    job->result = ESP_OK;
    xSemaphoreGive(job->ready);
    job = NULL;

    int wn_used = 0, mn_used = 0;
    int16_t stereo[640];
    bool listening = false;
    while (!s_stop) {
        bool prompt_pending = false;
        if (esp_vision_audio_transfer(stereo, sizeof(stereo), true) != ESP_OK) {
            ESP_LOGE("audio_sr", "microphone read failed");
            break;
        }
        if (s_wakeup && !listening) {
            xSemaphoreTake(s_lock, portMAX_DELAY);
            s_mn->clean(s_mn_data);
            xSemaphoreGive(s_lock);
            listening = true;
            mn_used = 0;
            prompt_pending = s_prompt != NULL;
        }
        for (int i = 0; i < 320 && !s_stop; i++) {
            int16_t sample = stereo[2 * i];
            if (!listening) {
                wn_buffer[wn_used++] = sample;
                if (wn_used == wn_size) {
                    xSemaphoreTake(s_lock, portMAX_DELAY);
                    wakenet_state_t state = s_wn->detect(s_wn_data, wn_buffer);
                    if (state == WAKENET_DETECTED) {
                        s_mn->clean(s_mn_data);
                        s_wakeup = true;
                        listening = true;
                        mn_used = 0;
                        prompt_pending = s_prompt != NULL;
                    }
                    xSemaphoreGive(s_lock);
                    wn_used = 0;
                    if (prompt_pending) {
                        break;
                    }
                }
            } else {
                mn_buffer[mn_used++] = sample;
                if (mn_used == mn_size) {
                    xSemaphoreTake(s_lock, portMAX_DELAY);
                    esp_mn_state_t state = s_mn->detect(s_mn_data, mn_buffer);
                    if (state == ESP_MN_STATE_DETECTED) {
                        esp_mn_results_t *result = s_mn->get_results(s_mn_data);
                        if (result && result->num > 0) {
                            int id = result->command_id[0];
                            s_latest_id = id;
                            unsigned int packed = (s_generation << 15) | (unsigned int)id;
                            mp_sched_schedule(MP_OBJ_FROM_PTR(&sr_callback_dispatch_obj), MP_OBJ_NEW_SMALL_INT(packed));
                        }
                    }
                    if (state == ESP_MN_STATE_DETECTED || state == ESP_MN_STATE_TIMEOUT) {
                        s_mn->clean(s_mn_data);
                        listening = false;
                        s_wakeup = false;
                        wn_used = 0;
                    }
                    xSemaphoreGive(s_lock);
                    mn_used = 0;
                }
            }
        }
        if (prompt_pending && !s_stop) {
            esp_err_t playback = esp_vision_audio_volume(esp_vision_audio_output_volume());
            for (size_t pos = 0; pos < s_prompt_samples && !s_stop && playback == ESP_OK;) {
                size_t frames = s_prompt_samples - pos;
                if (frames > 320) {
                    frames = 320;
                }
                for (size_t j = 0; j < frames; ++j) {
                    stereo[2 * j] = stereo[2 * j + 1] = s_prompt[pos + j];
                }
                playback = esp_vision_audio_transfer(stereo, frames * 4, false);
                pos += frames;
            }
            if (playback != ESP_OK) {
                ESP_LOGE("audio_sr", "wake-up response failed");
                break;
            }
            if (s_stop) {
                break;
            }
            if (esp_vision_audio_restart_capture() != ESP_OK) {
                ESP_LOGE("audio_sr", "microphone buffer reset failed");
                break;
            }
            xSemaphoreTake(s_lock, portMAX_DELAY);
            s_mn->clean(s_mn_data);
            xSemaphoreGive(s_lock);
            mn_used = 0;
        }
    }
    free(wn_buffer);
    free(mn_buffer);
    xSemaphoreTake(s_lock, portMAX_DELAY);
    sr_release_models();
    esp_vision_audio_deinit();
    s_running = false;
    xSemaphoreGive(s_lock);
    s_task_done = true;
    vTaskDeleteWithCaps(NULL);
    return;

init_failed:
    free(wn_buffer);
    free(mn_buffer);
    sr_release_models();
    esp_vision_audio_deinit();
    s_running = false;
    s_task_done = true;
    xSemaphoreGive(job->ready);
    vTaskDeleteWithCaps(NULL);
}

static void sr_check_running(void)
{
    if (!s_running) {
        mp_raise_msg(&mp_type_RuntimeError, MP_ERROR_TEXT("speech recognition not initialized"));
    }
}

static mp_obj_t sr_init(size_t n_args, const mp_obj_t *pos_args, mp_map_t *kw_args)
{
    enum { ARG_wakeup_word, ARG_timeout };
    static const mp_arg_t allowed[] = {
        {MP_QSTR_wakeup_word, MP_ARG_OBJ, {.u_obj = mp_const_none}},
        {MP_QSTR_timeout, MP_ARG_INT, {.u_int = 6000}},
    };
    mp_arg_val_t args[MP_ARRAY_SIZE(allowed)];
    mp_arg_parse_all(n_args, pos_args, kw_args, MP_ARRAY_SIZE(allowed), allowed, args);
    if (s_running) {
        mp_raise_OSError(MP_EBUSY);
    }
    if (s_lock) {
        esp_vision_audio_sr_reset();
    }
    int timeout = args[ARG_timeout].u_int;
    const char *prompt = NULL;
    if (mp_obj_is_int(args[ARG_wakeup_word].u_obj) && n_args == 1 && kw_args->used == 0) {
        timeout = mp_obj_get_int(args[ARG_wakeup_word].u_obj);
    } else if (args[ARG_wakeup_word].u_obj != mp_const_none) {
        prompt = mp_obj_str_get_str(args[ARG_wakeup_word].u_obj);
        if (!prompt[0]) {
            prompt = NULL;
        }
    }
    if (timeout < 100 || timeout > 60000) {
        mp_raise_ValueError(MP_ERROR_TEXT("timeout must be 100 to 60000 ms"));
    }
    if (esp_vision_audio_tts_busy() || esp_vision_xiaozhi_audio_busy()) {
        mp_raise_OSError(MP_EBUSY);
    }
    esp_vision_audio_reap_completed();
    if (prompt) {
        esp_vision_audio_tts_ensure();
        esp_err_t render = esp_vision_audio_render_prompt(prompt, &s_prompt, &s_prompt_samples);
        esp_vision_audio_tts_reset();
        if (render != ESP_OK) {
            if (render == ESP_ERR_NO_MEM) {
                mp_raise_msg(&mp_type_MemoryError, MP_ERROR_TEXT("wake-up response"));
            }
            mp_raise_msg(&mp_type_OSError, MP_ERROR_TEXT("wake-up response synthesis failed"));
        }
    } else {
        esp_vision_audio_tts_reset();
    }
    nlr_buf_t nlr;
    if (nlr_push(&nlr) == 0) {
        s_model_data = audio_model_load("/flash/models/srmodels.bin", SR_MODEL_SIZE, sr_model_sha256);
        nlr_pop();
    } else {
        sr_release_models();
        nlr_jump(nlr.ret_val);
    }
    /* ESP-SR's prebuilt model initializer does not check every allocation.
     * Keep room for its model workspace and runtime buffers before calling it. */
    if (heap_caps_get_free_size(MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT) < 4 * 1024 * 1024) {
        sr_release_models();
        mp_raise_msg(&mp_type_MemoryError, MP_ERROR_TEXT("speech recognition workspace"));
    }
    s_lock = xSemaphoreCreateMutex();
    if (!s_lock) {
        sr_release_models();
        mp_raise_msg(&mp_type_MemoryError, MP_ERROR_TEXT("speech recognition lock"));
    }
    esp_err_t result = prompt ? esp_vision_audio_init_duplex() : esp_vision_audio_init(true);
    if (result != ESP_OK) {
        vSemaphoreDelete(s_lock);
        s_lock = NULL;
        sr_release_models();
        mp_raise_msg_varg(&mp_type_OSError, MP_ERROR_TEXT("audio error: %s"), esp_err_to_name(result));
    }
    s_timeout = timeout;
    s_stop = false;
    s_wakeup = false;
    s_latest_id = 0;
    s_generation = (s_generation + 1) & 0x3fff;
    s_pending_clear = false;
    s_running = true;
    s_task_done = false;
    StaticSemaphore_t sem;
    sr_init_job_t job = {.ready = xSemaphoreCreateBinaryStatic(&sem), .result = ESP_FAIL};
    if (!job.ready || xTaskCreatePinnedToCoreWithCaps(sr_worker, "audio_sr", 32768, &job,
                                                      tskIDLE_PRIORITY + 3, NULL, 1,
                                                      MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT) != pdPASS) {
        if (job.ready) {
            vSemaphoreDelete(job.ready);
        }
        s_running = false;
        s_task_done = true;
        esp_vision_audio_deinit();
        sr_release_models();
        vSemaphoreDelete(s_lock);
        s_lock = NULL;
        mp_raise_msg(&mp_type_MemoryError, MP_ERROR_TEXT("speech recognition task"));
    }
    xSemaphoreTake(job.ready, portMAX_DELAY);
    vSemaphoreDelete(job.ready);
    if (job.result != ESP_OK) {
        vSemaphoreDelete(s_lock);
        s_lock = NULL;
        mp_raise_msg(&mp_type_OSError, MP_ERROR_TEXT("speech recognition initialization failed"));
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_KW(sr_init_obj, 0, sr_init);

void esp_vision_audio_sr_reset(void)
{
    s_generation = (s_generation + 1) & 0x3fff;
    s_stop = true;
    while (!s_task_done) {
        vTaskDelay(pdMS_TO_TICKS(10));
    }
    if (s_lock) {
        vSemaphoreDelete(s_lock);
        s_lock = NULL;
    }
    MP_STATE_PORT(audio_sr_callbacks) = MP_OBJ_NULL;
}

static mp_obj_t sr_deinit(void)
{
    esp_vision_audio_sr_reset();
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(sr_deinit_obj, sr_deinit);

typedef enum { SR_COMMAND_CLEAR, SR_COMMAND_ADD, SR_COMMAND_UPDATE } sr_command_op_t;
typedef struct {
    sr_command_op_t op;
    int id;
    const char *text;
    esp_err_t result;
    SemaphoreHandle_t done;
} sr_command_job_t;

static void sr_command_worker(void *arg)
{
    sr_command_job_t *job = arg;
    xSemaphoreTake(s_lock, portMAX_DELAY);
    job->result = ESP_ERR_INVALID_STATE;
    if (s_running) {
        if (job->op == SR_COMMAND_CLEAR) {
            job->result = esp_mn_commands_clear();
            if (job->result == ESP_OK) {
                s_pending_clear = false;
            }
        } else if (job->op == SR_COMMAND_ADD) {
            if (s_pending_clear) {
                (void)esp_mn_commands_clear();
                s_pending_clear = false;
            }
            job->result = esp_mn_commands_add(job->id, job->text);
        } else {
            bool empty = esp_mn_commands_get_from_index(0) == NULL;
            esp_mn_error_t *errors = empty ? NULL : esp_mn_commands_update();
            job->result = empty || errors ? ESP_ERR_INVALID_ARG : ESP_OK;
            if (job->result == ESP_OK) {
                s_pending_clear = true;
            }
        }
    }
    xSemaphoreGive(s_lock);
    xSemaphoreGive(job->done);
    vTaskSuspend(NULL);
}

static esp_err_t sr_command(sr_command_job_t *job)
{
    sr_check_running();
    StaticSemaphore_t sem;
    TaskHandle_t task = NULL;
    job->done = xSemaphoreCreateBinaryStatic(&sem);
    if (!job->done || xTaskCreatePinnedToCoreWithCaps(sr_command_worker, "sr_command", 24576, job,
                                                      tskIDLE_PRIORITY + 3, &task, 1,
                                                      MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT) != pdPASS) {
        if (job->done) {
            vSemaphoreDelete(job->done);
        }
        return ESP_ERR_NO_MEM;
    }
    xSemaphoreTake(job->done, portMAX_DELAY);
    vTaskDeleteWithCaps(task);
    vSemaphoreDelete(job->done);
    return job->result;
}

static mp_obj_t sr_clear(void)
{
    sr_command_job_t job = {.op = SR_COMMAND_CLEAR};
    esp_err_t ret = sr_command(&job);
    if (ret == ESP_ERR_NO_MEM) {
        mp_raise_msg(&mp_type_MemoryError, MP_ERROR_TEXT("speech command task"));
    }
    if (ret != ESP_OK) {
        mp_raise_OSError(MP_EIO);
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(sr_clear_obj, sr_clear);

static mp_obj_t sr_add(mp_obj_t id_in, mp_obj_t text_in)
{
    int id = mp_obj_get_int(id_in);
    if (id <= 0 || id > 32767) {
        mp_raise_ValueError(MP_ERROR_TEXT("command id must be 1 to 32767"));
    }
    sr_command_job_t job = {.op = SR_COMMAND_ADD, .id = id, .text = mp_obj_str_get_str(text_in)};
    esp_err_t ret = sr_command(&job);
    if (ret == ESP_ERR_NO_MEM) {
        mp_raise_msg(&mp_type_MemoryError, MP_ERROR_TEXT("speech command task"));
    }
    if (ret != ESP_OK) {
        mp_raise_OSError(MP_EINVAL);
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_2(sr_add_obj, sr_add);

static mp_obj_t sr_update(void)
{
    sr_command_job_t job = {.op = SR_COMMAND_UPDATE};
    esp_err_t ret = sr_command(&job);
    if (ret == ESP_ERR_NO_MEM) {
        mp_raise_msg(&mp_type_MemoryError, MP_ERROR_TEXT("speech command task"));
    }
    if (ret != ESP_OK) {
        mp_raise_ValueError(MP_ERROR_TEXT("invalid or empty speech commands"));
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(sr_update_obj, sr_update);

static mp_obj_t sr_set_callback(mp_obj_t id, mp_obj_t callback)
{
    sr_check_running();
    (void)mp_obj_get_int(id);
    if (!mp_obj_is_callable(callback)) {
        mp_raise_TypeError(MP_ERROR_TEXT("callback must be callable"));
    }
    if (MP_STATE_PORT(audio_sr_callbacks) == MP_OBJ_NULL) {
        MP_STATE_PORT(audio_sr_callbacks) = mp_obj_new_dict(0);
    }
    mp_obj_dict_store(MP_STATE_PORT(audio_sr_callbacks), id, callback);
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_2(sr_set_callback_obj, sr_set_callback);

static mp_obj_t sr_get_latest_id(void)
{
    sr_check_running();
    return mp_obj_new_int(atomic_exchange(&s_latest_id, 0));
}
static MP_DEFINE_CONST_FUN_OBJ_0(sr_get_latest_id_obj, sr_get_latest_id);

static mp_obj_t sr_reset_latest_id(void)
{
    s_latest_id = 0;
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(sr_reset_latest_id_obj, sr_reset_latest_id);

static mp_obj_t sr_get_wakeup_flag(void)
{
    sr_check_running();
    return MP_OBJ_NEW_SMALL_INT(s_wakeup ? 1 : 0);
}
static MP_DEFINE_CONST_FUN_OBJ_0(sr_get_wakeup_flag_obj, sr_get_wakeup_flag);

static mp_obj_t sr_trigger_wakeup(void)
{
    sr_check_running();
    s_wakeup = true;
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(sr_trigger_wakeup_obj, sr_trigger_wakeup);

static const mp_rom_map_elem_t sr_globals_table[] = {
    {MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_sr)},
    {MP_ROM_QSTR(MP_QSTR_init), MP_ROM_PTR(&sr_init_obj)},
    {MP_ROM_QSTR(MP_QSTR_deinit), MP_ROM_PTR(&sr_deinit_obj)},
    {MP_ROM_QSTR(MP_QSTR_clear), MP_ROM_PTR(&sr_clear_obj)},
    {MP_ROM_QSTR(MP_QSTR_add), MP_ROM_PTR(&sr_add_obj)},
    {MP_ROM_QSTR(MP_QSTR_update), MP_ROM_PTR(&sr_update_obj)},
    {MP_ROM_QSTR(MP_QSTR_set_callback), MP_ROM_PTR(&sr_set_callback_obj)},
    {MP_ROM_QSTR(MP_QSTR_get_latest_id), MP_ROM_PTR(&sr_get_latest_id_obj)},
    {MP_ROM_QSTR(MP_QSTR_reset_latest_id), MP_ROM_PTR(&sr_reset_latest_id_obj)},
    {MP_ROM_QSTR(MP_QSTR_get_wakeup_flag), MP_ROM_PTR(&sr_get_wakeup_flag_obj)},
    {MP_ROM_QSTR(MP_QSTR_trigger_wakeup), MP_ROM_PTR(&sr_trigger_wakeup_obj)},
};
static MP_DEFINE_CONST_DICT(sr_globals, sr_globals_table);
const mp_obj_module_t esp_vision_audio_sr_module = {
    .base = {&mp_type_module}, .globals = (mp_obj_dict_t *) &sr_globals,
};
