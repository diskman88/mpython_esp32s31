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
#include "esp_tts.h"
#include "esp_tts_voice_template.h"
#include "py/runtime.h"
#include "py/mperrno.h"
#include "audio.h"
#include "py_audio_model.h"

#define TTS_VOICE_SIZE 2938039
static const uint8_t voice_sha256[32] = {
    0xe4, 0xaa, 0xad, 0xc1, 0x56, 0x6b, 0x98, 0x4e, 0x3f, 0xfc, 0x47, 0xf6, 0x54, 0xff, 0x52, 0xed,
    0x3f, 0xb8, 0xf5, 0xaf, 0x42, 0x0f, 0xfb, 0x18, 0x7b, 0xd8, 0xa8, 0x74, 0x17, 0x06, 0xd3, 0x82,
};
static uint8_t *s_voice_data;
static esp_tts_voice_t *s_voice;
static esp_tts_handle_t s_tts;
static _Atomic bool s_speaking;
static _Atomic bool s_stop;
int esp_vision_audio_output_volume(void);
void esp_vision_audio_reap_completed(void);
bool esp_vision_audio_sr_busy(void);
bool esp_vision_xiaozhi_audio_busy(void);

bool esp_vision_audio_tts_busy(void)
{
    return s_speaking;
}

typedef struct {
    SemaphoreHandle_t done;
    bool ok;
} tts_init_job_t;

static void tts_init_worker(void *arg)
{
    tts_init_job_t *job = arg;
    /* ESP-SR treats the voice data as read-only. */
    s_voice = esp_tts_voice_set_init(&esp_tts_voice_template, s_voice_data);
    if (s_voice) {
        s_tts = esp_tts_create(s_voice);
    }
    job->ok = s_tts != NULL;
    xSemaphoreGive(job->done);
    vTaskDelete(NULL);
}

static mp_obj_t tts_model_init(void)
{
    if (s_tts) {
        return mp_const_none;
    }
    if (esp_vision_audio_sr_busy() || esp_vision_xiaozhi_audio_busy()) {
        mp_raise_OSError(MP_EBUSY);
    }
    s_voice_data = audio_model_load("/flash/models/esp_tts_voice_data_xiaole.dat",
                                    TTS_VOICE_SIZE, voice_sha256);
    StaticSemaphore_t semaphore;
    tts_init_job_t job = {.done = xSemaphoreCreateBinaryStatic(&semaphore)};
    if (!job.done || xTaskCreatePinnedToCore(tts_init_worker, "tts_init", 24576, &job,
                                             tskIDLE_PRIORITY + 3, NULL, 1) != pdPASS) {
        if (job.done) {
            vSemaphoreDelete(job.done);
        }
        free(s_voice_data);
        s_voice_data = NULL;
        mp_raise_msg(&mp_type_MemoryError, MP_ERROR_TEXT("TTS task"));
    }
    xSemaphoreTake(job.done, portMAX_DELAY);
    vSemaphoreDelete(job.done);
    if (!job.ok) {
        if (s_voice) {
            esp_tts_voice_set_free(s_voice);
            s_voice = NULL;
        }
        free(s_voice_data);
        s_voice_data = NULL;
        mp_raise_msg(&mp_type_OSError, MP_ERROR_TEXT("TTS model initialization failed"));
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(tts_model_init_obj, tts_model_init);

void esp_vision_audio_tts_ensure(void)
{
    (void)tts_model_init();
}

typedef struct {
    char *text;
} tts_speak_job_t;

static void tts_speak_worker(void *arg)
{
    tts_speak_job_t *job = arg;
    int16_t stereo[1024];
    bool ok = esp_tts_parse_chinese(s_tts, job->text);
    while (ok && !s_stop) {
        int count = 0;
        const int16_t *pcm = esp_tts_stream_play(s_tts, &count, 0);
        if (count <= 0 || !pcm) {
            break;
        }
        while (count > 0 && !s_stop) {
            int frames = count > 512 ? 512 : count;
            for (int i = 0; i < frames; i++) {
                stereo[2 * i] = stereo[2 * i + 1] = pcm[i];
            }
            if (esp_vision_audio_transfer(stereo, frames * 4, false) != ESP_OK) {
                ok = false;
                break;
            }
            pcm += frames;
            count -= frames;
        }
    }
    if (!ok) {
        ESP_LOGE("audio_tts", "speech synthesis or output failed");
    }
    esp_tts_stream_reset(s_tts);
    free(job->text);
    free(job);
    esp_vision_audio_deinit();
    s_speaking = false;
    vTaskDeleteWithCaps(NULL);
}

static esp_err_t tts_start(const char *text)
{
    if (!s_tts) {
        return ESP_ERR_INVALID_STATE;
    }
    if (s_speaking) {
        return ESP_ERR_INVALID_STATE;
    }
    tts_speak_job_t *job = malloc(sizeof(*job));
    if (!job) {
        return ESP_ERR_NO_MEM;
    }
    job->text = strdup(text);
    if (!job->text) {
        free(job);
        return ESP_ERR_NO_MEM;
    }
    esp_err_t ret = esp_vision_audio_init(false);
    if (ret != ESP_OK) {
        free(job->text);
        free(job);
        return ret;
    }
    ret = esp_vision_audio_volume(esp_vision_audio_output_volume());
    if (ret != ESP_OK) {
        esp_vision_audio_deinit();
        free(job->text);
        free(job);
        return ret;
    }
    s_stop = false;
    s_speaking = true;
    if (xTaskCreatePinnedToCoreWithCaps(tts_speak_worker, "tts_speak", 24576, job,
                                        tskIDLE_PRIORITY + 3, NULL, 1,
                                        MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT) != pdPASS) {
        s_speaking = false;
        esp_vision_audio_deinit();
        free(job->text);
        free(job);
        return ESP_ERR_NO_MEM;
    }
    return ESP_OK;
}

/* Render a spoken response before opening the recognition workspace.
 * The recognizer keeps only mono PCM, never the full voice database. */
typedef struct {
    const char *text;
    SemaphoreHandle_t done;
    int16_t *pcm;
    size_t samples;
    esp_err_t result;
} tts_prompt_job_t;

static void tts_prompt_worker(void *arg)
{
    tts_prompt_job_t *job = arg;
    size_t capacity = 0;
    if (esp_tts_parse_chinese(s_tts, job->text)) {
        for (;;) {
            int count = 0;
            const int16_t *pcm = esp_tts_stream_play(s_tts, &count, 0);
            if (!pcm || count <= 0) {
                if (count == 0 && job->samples) {
                    job->result = ESP_OK;
                }
                break;
            }
            if ((size_t)count > SIZE_MAX / (2 * sizeof(int16_t)) - job->samples) {
                job->result = ESP_ERR_NO_MEM;
                break;
            }
            size_t needed = job->samples + count;
            if (needed > capacity) {
                capacity = needed > capacity * 2 ? needed : capacity * 2;
                int16_t *next = heap_caps_realloc(job->pcm, capacity * sizeof(int16_t),
                                                  MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
                if (!next) {
                    job->result = ESP_ERR_NO_MEM;
                    break;
                }
                job->pcm = next;
            }
            memcpy(job->pcm + job->samples, pcm, count * sizeof(int16_t));
            job->samples = needed;
        }
    }
    esp_tts_stream_reset(s_tts);
    xSemaphoreGive(job->done);
    vTaskDeleteWithCaps(NULL);
}

esp_err_t esp_vision_audio_render_prompt(const char *text, int16_t **pcm, size_t *samples)
{
    StaticSemaphore_t sem;
    tts_prompt_job_t job = {.text = text, .done = xSemaphoreCreateBinaryStatic(&sem), .result = ESP_FAIL};
    if (!job.done) {
        return ESP_ERR_NO_MEM;
    }
    if (xTaskCreatePinnedToCoreWithCaps(tts_prompt_worker, "tts_prompt", 24576, &job,
                                        tskIDLE_PRIORITY + 3, NULL, 1,
                                        MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT) != pdPASS) {
        vSemaphoreDelete(job.done);
        return ESP_ERR_NO_MEM;
    }
    xSemaphoreTake(job.done, portMAX_DELAY);
    vSemaphoreDelete(job.done);
    if (job.result != ESP_OK) {
        free(job.pcm);
        return job.result;
    }
    *pcm = job.pcm;
    *samples = job.samples;
    return ESP_OK;
}

static mp_obj_t tts_generate(mp_obj_t text_in)
{
    esp_vision_audio_reap_completed();
    if (esp_vision_audio_sr_busy() || esp_vision_xiaozhi_audio_busy()) {
        mp_raise_OSError(MP_EBUSY);
    }
    const char *text = mp_obj_str_get_str(text_in);
    esp_vision_audio_tts_ensure();
    esp_err_t ret = tts_start(text);
    if (ret != ESP_OK) {
        mp_raise_msg_varg(&mp_type_OSError, MP_ERROR_TEXT("TTS error: %s"), esp_err_to_name(ret));
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(tts_generate_obj, tts_generate);

void esp_vision_audio_tts_stop(void)
{
    s_stop = true;
    while (s_speaking) {
        vTaskDelay(pdMS_TO_TICKS(10));
    }
}

void esp_vision_audio_tts_reset(void)
{
    esp_vision_audio_tts_stop();
    if (s_tts) {
        esp_tts_destroy(s_tts);
        s_tts = NULL;
    }
    if (s_voice) {
        esp_tts_voice_set_free(s_voice);
        s_voice = NULL;
    }
    if (s_voice_data) {
        free(s_voice_data);
        s_voice_data = NULL;
    }
}

static const mp_rom_map_elem_t tts_globals_table[] = {
    {MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_tts)},
    {MP_ROM_QSTR(MP_QSTR_model_init), MP_ROM_PTR(&tts_model_init_obj)},
    {MP_ROM_QSTR(MP_QSTR_generate), MP_ROM_PTR(&tts_generate_obj)},
};
static MP_DEFINE_CONST_DICT(tts_globals, tts_globals_table);
const mp_obj_module_t esp_vision_audio_tts_module = {
    .base = {&mp_type_module}, .globals = (mp_obj_dict_t *) &tts_globals,
};
