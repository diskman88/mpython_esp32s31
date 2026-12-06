/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0
 */
#include <stdatomic.h>
#include <stdlib.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#include "freertos/idf_additions.h"
#include "esp_heap_caps.h"
#include "esp_event.h"
#include "esp_http_client.h"
#include "esp_opus_enc.h"
#include "esp_opus_dec.h"
#include "esp_xiaozhi_chat.h"
#include "esp_xiaozhi_info.h"
#include "esp_xiaozhi_protocol.h"
#include "py/runtime.h"
#include "py/mperrno.h"
#include "audio.h"

enum { XZ_IDLE, XZ_CONNECTING, XZ_CONNECTED, XZ_LISTENING, XZ_SPEAKING, XZ_ERROR, XZ_WAITING };
MP_REGISTER_ROOT_POINTER(mp_obj_t xiaozhi_state_callback);
MP_REGISTER_ROOT_POINTER(mp_obj_t xiaozhi_stt_callback);
MP_REGISTER_ROOT_POINTER(mp_obj_t xiaozhi_tts_callback);
MP_REGISTER_ROOT_POINTER(mp_obj_t xiaozhi_llm_callback);
typedef struct {
    uint16_t length;
    uint8_t bytes[1275];
} xz_packet_t;
typedef struct {
    int type;
    int value;
    char text[384];
} xz_event_t;
static esp_xiaozhi_chat_handle_t s_chat;
static QueueHandle_t s_packets;
static QueueHandle_t s_events;
static _Atomic bool s_worker_running;
static _Atomic bool s_close;
static _Atomic bool s_begin;
static _Atomic bool s_end;
static _Atomic bool s_tts_started;
static _Atomic bool s_overflow;
static _Atomic bool s_media_reserved;
static _Atomic int s_protocol_error;
static _Atomic int s_http_status;
static _Atomic int s_state = XZ_IDLE;
static portMUX_TYPE s_guard = portMUX_INITIALIZER_UNLOCKED;
static TaskHandle_t s_worker_task;
static esp_event_handler_instance_t s_transport_events;
static esp_xiaozhi_chat_info_t s_activation_info;
static bool s_activation_pending;

bool esp_vision_audio_sr_busy(void);
bool esp_vision_audio_tts_busy(void);
void esp_vision_audio_reap_completed(void);
int esp_vision_audio_output_volume(void);

int esp_vision_xiaozhi_http_status(esp_http_client_handle_t client)
{
    int status = esp_http_client_get_status_code(client);
    s_http_status = status;
    return status;
}

bool esp_vision_xiaozhi_audio_busy(void)
{
    return s_media_reserved;
}

static void xz_event(int type, int value, const char *text)
{
    if (!s_events) {
        return;
    }
    xz_event_t event = {.type = type, .value = value};
    if (text) {
        size_t len = strlen(text);
        if (len >= sizeof(event.text)) {
            s_overflow = true;
            return;
        }
        memcpy(event.text, text, len + 1);
    }
    if (xQueueSend(s_events, &event, 0) != pdTRUE) {
        s_overflow = true;
    }
}

static void xz_audio_callback(const uint8_t *data, int length, void *ctx)
{
    (void)ctx;
    if (!s_packets || !data || length <= 0 || length > 1275) {
        s_overflow = true;
        return;
    }
    xz_packet_t packet = {.length = length};
    memcpy(packet.bytes, data, length);
    if (xQueueSend(s_packets, &packet, 0) != pdTRUE) {
        s_overflow = true;
    }
}

static void xz_event_callback(esp_xiaozhi_chat_event_t event, void *data, void *ctx)
{
    (void)ctx;
    if (event == ESP_XIAOZHI_CHAT_EVENT_CHAT_TEXT && data) {
        const esp_xiaozhi_chat_text_data_t *text = data;
        xz_event(event, text->role, text->text);
    } else if (event == ESP_XIAOZHI_CHAT_EVENT_CHAT_TTS_STATE && data) {
        const esp_xiaozhi_chat_tts_state_t *tts = data;
        xz_event(event, tts->state, tts->text);
        if (tts->state == ESP_XIAOZHI_CHAT_TTS_STATE_START) {
            s_tts_started = true;
        } else if (tts->state == ESP_XIAOZHI_CHAT_TTS_STATE_STOP && s_packets) {
            xz_packet_t end = {0};
            if (xQueueSend(s_packets, &end, 0) != pdTRUE) {
                s_overflow = true;
            }
        }
    } else if (event == ESP_XIAOZHI_CHAT_EVENT_CHAT_ERROR && data) {
        const esp_xiaozhi_chat_error_info_t *error = data;
        xz_event(event, error->code, error->source);
        s_protocol_error = error->code ? error->code : ESP_FAIL;
        s_state = XZ_ERROR;
    } else if (event == ESP_XIAOZHI_CHAT_EVENT_CHAT_EMOJI && data) {
        xz_event(event, 0, data);
    }
}

static void xz_set_state(int state)
{
    s_state = state;
    xz_event(-1, state, NULL);
}

static void xz_transport_event(void *arg, esp_event_base_t base, int32_t event, void *data)
{
    (void)arg;
    (void)base;
    (void)data;
    if (event == ESP_XIAOZHI_CHAT_EVENT_CONNECTED && s_state == XZ_IDLE) {
        xz_set_state(XZ_CONNECTED);
    } else if (event == ESP_XIAOZHI_CHAT_EVENT_DISCONNECTED && !s_close) {
        s_protocol_error = ESP_ERR_INVALID_STATE;
        xz_event(-2, ESP_ERR_INVALID_STATE, "transport disconnected");
        xz_set_state(XZ_ERROR);
    }
}

static void xz_worker(void *arg)
{
    (void)arg;
    void *encoder = NULL;
    esp_audio_dec_handle_t decoder = NULL;
    bool device_open = false;
    bool recording = false;
    bool channel_open = false;
    uint8_t *stereo = malloc(3840);
    uint8_t *mono = malloc(1920);
    uint8_t *encoded = malloc(8192);
    TickType_t wait_start = 0;
    if (!stereo || !mono || !encoded) {
        xz_event(-2, ESP_ERR_NO_MEM, "audio buffers");
        xz_set_state(XZ_ERROR);
        goto done;
    }
    while (!s_close) {
        if (s_overflow) {
            xz_event(-2, ESP_ERR_NO_MEM, "audio or event queue full");
            xz_set_state(XZ_ERROR);
            break;
        }
        if (s_protocol_error) {
            xz_set_state(XZ_ERROR);
            break;
        }
        if (atomic_exchange(&s_begin, false)) {
            xz_set_state(XZ_CONNECTING);
            esp_xiaozhi_chat_audio_t params = {.format = "opus", .sample_rate = 16000,
                                               .channels = 1, .frame_duration = 60
                                              };
            esp_err_t ret = esp_xiaozhi_chat_open_audio_channel(s_chat, &params, NULL, 0);
            if (ret != ESP_OK) {
                xz_event(-2, ret, "open audio channel");
                xz_set_state(XZ_ERROR);
                break;
            }
            channel_open = true;
            TickType_t started = xTaskGetTickCount();
            while (!s_close && !esp_xiaozhi_chat_is_audio_channel_opened(s_chat) &&
                    xTaskGetTickCount() - started < pdMS_TO_TICKS(15000)) {
                vTaskDelay(pdMS_TO_TICKS(50));
            }
            if (s_close) {
                break;
            }
            if (!esp_xiaozhi_chat_is_audio_channel_opened(s_chat)) {
                xz_event(-2, ESP_ERR_TIMEOUT, "audio channel handshake");
                xz_set_state(XZ_ERROR);
                break;
            }
            ret = esp_xiaozhi_chat_send_start_listening(s_chat, ESP_XIAOZHI_CHAT_LISTENING_MODE_MANUAL);
            if (ret != ESP_OK || (ret = esp_vision_audio_init(true)) != ESP_OK) {
                xz_event(-2, ret, "start microphone");
                xz_set_state(XZ_ERROR);
                break;
            }
            device_open = true;
            recording = true;
            esp_opus_enc_config_t config = ESP_OPUS_ENC_CONFIG_DEFAULT();
            config.sample_rate = 16000;
            config.channel = 1;
            config.bits_per_sample = 16;
            config.bitrate = 24000;
            config.frame_duration = ESP_OPUS_ENC_FRAME_DURATION_60_MS;
            config.application_mode = ESP_OPUS_ENC_APPLICATION_VOIP;
            int input_size = 0, output_size = 0;
            if (esp_opus_enc_open(&config, sizeof(config), &encoder) != ESP_AUDIO_ERR_OK ||
                    esp_opus_enc_get_frame_size(encoder, &input_size, &output_size) != ESP_AUDIO_ERR_OK ||
                    input_size != 1920 || output_size <= 0 || output_size > 8192) {
                xz_event(-2, ESP_FAIL, "Opus encoder");
                xz_set_state(XZ_ERROR);
                break;
            }
            xz_set_state(XZ_LISTENING);
        }
        if (recording) {
            if (s_end || s_tts_started) {
                esp_opus_enc_close(encoder);
                encoder = NULL;
                esp_vision_audio_deinit();
                device_open = false;
                recording = false;
                if (esp_xiaozhi_chat_send_stop_listening(s_chat) != ESP_OK) {
                    xz_event(-2, ESP_FAIL, "stop listening");
                    xz_set_state(XZ_ERROR);
                    break;
                }
                wait_start = xTaskGetTickCount();
                xz_set_state(XZ_WAITING);
                continue;
            }
            if (esp_vision_audio_transfer(stereo, 3840, true) != ESP_OK) {
                xz_event(-2, ESP_FAIL, "microphone read");
                xz_set_state(XZ_ERROR);
                break;
            }
            for (int i = 0; i < 960; i++) {
                mono[2 * i] = stereo[4 * i];
                mono[2 * i + 1] = stereo[4 * i + 1];
            }
            esp_audio_enc_in_frame_t in = {.buffer = mono, .len = 1920};
            esp_audio_enc_out_frame_t out = {.buffer = encoded, .len = 8192};
            if (esp_opus_enc_process(encoder, &in, &out) != ESP_AUDIO_ERR_OK || !out.encoded_bytes ||
                    esp_xiaozhi_chat_send_audio_data(s_chat, (const char *)encoded, out.encoded_bytes) != ESP_OK) {
                xz_event(-2, ESP_FAIL, "send microphone audio");
                xz_set_state(XZ_ERROR);
                break;
            }
            continue;
        }
        xz_packet_t packet;
        if (xQueueReceive(s_packets, &packet, pdMS_TO_TICKS(50)) == pdTRUE) {
            wait_start = xTaskGetTickCount();
            if (!packet.length) {
                if (decoder) {
                    (void)esp_opus_dec_close(decoder);
                    decoder = NULL;
                }
                if (device_open) {
                    esp_vision_audio_deinit();
                    device_open = false;
                }
                if (channel_open) {
                    (void)esp_xiaozhi_chat_close_audio_channel(s_chat);
                    channel_open = false;
                }
                s_media_reserved = false;
                xz_set_state(XZ_CONNECTED);
                continue;
            }
            if (s_state != XZ_WAITING && s_state != XZ_SPEAKING) {
                xz_event(-2, ESP_ERR_INVALID_STATE, "unexpected response audio");
                xz_set_state(XZ_ERROR);
                break;
            }
            if (!decoder) {
                esp_xiaozhi_chat_audio_t params = {0};
                if (esp_xiaozhi_chat_get_audio_params(s_chat, &params) != ESP_OK ||
                        params.frame_duration != 60 || params.channels != 1 ||
                        !params.format || strcmp(params.format, "opus") != 0 ||
                        esp_vision_audio_init(false) != ESP_OK) {
                    xz_event(-2, ESP_FAIL, "playback format or device");
                    xz_set_state(XZ_ERROR);
                    break;
                }
                device_open = true;
                if (esp_vision_audio_volume(esp_vision_audio_output_volume()) != ESP_OK) {
                    xz_set_state(XZ_ERROR);
                    break;
                }
                esp_opus_dec_cfg_t config = ESP_OPUS_DEC_CONFIG_DEFAULT();
                config.sample_rate = 16000;
                config.channel = 1;
                config.frame_duration = ESP_OPUS_DEC_FRAME_DURATION_60_MS;
                if (esp_opus_dec_open(&config, sizeof(config), &decoder) != ESP_AUDIO_ERR_OK) {
                    xz_event(-2, ESP_FAIL, "Opus decoder");
                    xz_set_state(XZ_ERROR);
                    break;
                }
                xz_set_state(XZ_SPEAKING);
            }
            esp_audio_dec_in_raw_t in = {.buffer = packet.bytes, .len = packet.length};
            esp_audio_dec_out_frame_t out = {.buffer = mono, .len = 1920};
            esp_audio_dec_info_t info = {0};
            if (esp_opus_dec_decode(decoder, &in, &out, &info) != ESP_AUDIO_ERR_OK ||
                    in.consumed != packet.length || out.decoded_size > 1920 || (out.decoded_size & 1)) {
                xz_event(-2, ESP_FAIL, "decode response");
                xz_set_state(XZ_ERROR);
                break;
            }
            for (size_t i = 0; i < out.decoded_size / 2; i++) {
                stereo[4 * i] = stereo[4 * i + 2] = mono[2 * i];
                stereo[4 * i + 1] = stereo[4 * i + 3] = mono[2 * i + 1];
            }
            if (esp_vision_audio_transfer(stereo, out.decoded_size * 2, false) != ESP_OK) {
                xz_event(-2, ESP_FAIL, "speaker write");
                xz_set_state(XZ_ERROR);
                break;
            }
        } else if ((s_state == XZ_WAITING || s_state == XZ_SPEAKING) &&
                   xTaskGetTickCount() - wait_start > pdMS_TO_TICKS(30000)) {
            xz_event(-2, ESP_ERR_TIMEOUT, "response timeout");
            xz_set_state(XZ_ERROR);
            break;
        }
    }
done:
    if (encoder) {
        esp_opus_enc_close(encoder);
    }
    if (decoder) {
        (void)esp_opus_dec_close(decoder);
    }
    if (device_open) {
        esp_vision_audio_deinit();
    }
    if (channel_open) {
        (void)esp_xiaozhi_chat_close_audio_channel(s_chat);
    }
    free(encoded);
    free(mono);
    free(stereo);
    portENTER_CRITICAL(&s_guard);
    s_media_reserved = false;
    s_worker_running = false;
    portEXIT_CRITICAL(&s_guard);
    vTaskSuspend(NULL);
}

typedef struct {
    SemaphoreHandle_t done;
    esp_err_t result;
    char activation[128];
    esp_xiaozhi_chat_info_t activation_info;
} xz_init_job_t;

static void xz_init_worker(void *arg)
{
    xz_init_job_t *job = arg;
    esp_xiaozhi_chat_info_t info = {0};
    esp_xiaozhi_protocol_capabilities_t capabilities = {.udp_probe = true};
    job->result = esp_xiaozhi_protocol_set_capabilities(&capabilities);
    if (job->result == ESP_OK) {
        job->result = esp_xiaozhi_chat_get_info(&info);
    }
    if (job->result == ESP_OK && info.has_activation_code && info.activation_code) {
        size_t size = strlen(info.activation_code);
        if (size >= sizeof(job->activation)) {
            job->result = ESP_ERR_INVALID_SIZE;
        } else {
            memcpy(job->activation, info.activation_code, size + 1);
            job->activation_info = info;
            memset(&info, 0, sizeof(info));
        }
    } else if (job->result == ESP_OK) {
        esp_xiaozhi_chat_config_t config = ESP_XIAOZHI_CHAT_DEFAULT_CONFIG();
        config.audio_callback = xz_audio_callback;
        config.event_callback = xz_event_callback;
        config.has_mqtt_config = info.has_mqtt_config;
        config.has_websocket_config = info.has_websocket_config;
        job->result = esp_xiaozhi_chat_init(&config, &s_chat);
        if (job->result == ESP_OK) {
            job->result = esp_event_handler_instance_register(ESP_XIAOZHI_CHAT_EVENTS, ESP_EVENT_ANY_ID,
                                                              xz_transport_event, NULL, &s_transport_events);
        }
        if (job->result == ESP_OK) {
            job->result = esp_xiaozhi_chat_start(s_chat);
        }
    }
    esp_xiaozhi_chat_free_info(&info);
    xSemaphoreGive(job->done);
    vTaskSuspend(NULL);
}

static esp_err_t xz_cleanup(void)
{
    s_close = true;
    while (s_worker_running) {
        vTaskDelay(pdMS_TO_TICKS(10));
    }
    if (s_worker_task) {
        vTaskDeleteWithCaps(s_worker_task);
        s_worker_task = NULL;
    }
    if (s_chat) {
        esp_err_t ret = esp_xiaozhi_chat_stop(s_chat);
        if (ret != ESP_OK) {
            return ret;
        }
        if (s_transport_events) {
            ret = esp_event_handler_instance_unregister(ESP_XIAOZHI_CHAT_EVENTS, ESP_EVENT_ANY_ID, s_transport_events);
            if (ret != ESP_OK) {
                return ret;
            }
            s_transport_events = NULL;
        }
        ret = esp_xiaozhi_chat_deinit(s_chat);
        if (ret != ESP_OK) {
            return ret;
        }
        s_chat = 0;
    }
    if (s_packets) {
        vQueueDeleteWithCaps(s_packets);
        s_packets = NULL;
    }
    if (s_events) {
        vQueueDeleteWithCaps(s_events);
        s_events = NULL;
    }
    s_state = XZ_IDLE;
    return ESP_OK;
}

static void xz_clear_callbacks(void)
{
    MP_STATE_PORT(xiaozhi_state_callback) = MP_OBJ_NULL;
    MP_STATE_PORT(xiaozhi_stt_callback) = MP_OBJ_NULL;
    MP_STATE_PORT(xiaozhi_tts_callback) = MP_OBJ_NULL;
    MP_STATE_PORT(xiaozhi_llm_callback) = MP_OBJ_NULL;
}

bool esp_vision_xiaozhi_reset(void)
{
    xz_clear_callbacks();
    if (s_activation_pending) {
        esp_xiaozhi_chat_free_info(&s_activation_info);
        memset(&s_activation_info, 0, sizeof(s_activation_info));
        s_activation_pending = false;
    }
    return xz_cleanup() == ESP_OK;
}

static mp_obj_t xz_init(void)
{
    if (s_chat || s_worker_task || s_activation_pending) {
        mp_raise_msg(&mp_type_RuntimeError, MP_ERROR_TEXT("Xiaozhi already initialized"));
    }
    s_packets = xQueueCreateWithCaps(128, sizeof(xz_packet_t), MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    s_events = xQueueCreateWithCaps(24, sizeof(xz_event_t), MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!s_packets || !s_events) {
        (void)xz_cleanup();
        mp_raise_msg(&mp_type_MemoryError, MP_ERROR_TEXT("Xiaozhi queues"));
    }
    s_overflow = false;
    s_protocol_error = 0;
    s_http_status = 0;
    s_close = false;
    s_begin = false;
    s_end = false;
    s_media_reserved = false;
    StaticSemaphore_t sem;
    xz_init_job_t job = {.done = xSemaphoreCreateBinaryStatic(&sem), .result = ESP_FAIL};
    TaskHandle_t task = NULL;
    if (!job.done || xTaskCreatePinnedToCoreWithCaps(xz_init_worker, "xiaozhi_init", 32768, &job,
                                                     tskIDLE_PRIORITY + 3, &task, 1,
                                                     MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT) != pdPASS) {
        if (job.done) {
            vSemaphoreDelete(job.done);
        }
        (void)xz_cleanup();
        mp_raise_msg(&mp_type_MemoryError, MP_ERROR_TEXT("Xiaozhi task"));
    }
    xSemaphoreTake(job.done, portMAX_DELAY);
    vTaskDeleteWithCaps(task);
    vSemaphoreDelete(job.done);
    if (job.activation[0]) {
        (void)xz_cleanup();
        s_activation_info = job.activation_info;
        s_activation_pending = true;
        return mp_obj_new_str(job.activation, strlen(job.activation));
    }
    if (job.result != ESP_OK) {
        esp_err_t cleanup = xz_cleanup();
        if (cleanup != ESP_OK) {
            mp_raise_msg_varg(&mp_type_OSError, MP_ERROR_TEXT("Xiaozhi cleanup error: %s"), esp_err_to_name(cleanup));
        }
        if (job.result == ESP_ERR_INVALID_RESPONSE && s_http_status && s_http_status != 200) {
            mp_raise_msg_varg(&mp_type_OSError, MP_ERROR_TEXT("Xiaozhi HTTP status: %d"), s_http_status);
        }
        mp_raise_msg_varg(&mp_type_OSError, MP_ERROR_TEXT("Xiaozhi connect error: %s"), esp_err_to_name(job.result));
    }
    s_worker_running = true;
    if (xTaskCreatePinnedToCoreWithCaps(xz_worker, "xiaozhi_audio", 32768, NULL,
                                        tskIDLE_PRIORITY + 3, &s_worker_task, 1,
                                        MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT) != pdPASS) {
        s_worker_running = false;
        (void)xz_cleanup();
        mp_raise_msg(&mp_type_MemoryError, MP_ERROR_TEXT("Xiaozhi audio task"));
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(xz_init_obj, xz_init);

typedef struct {
    SemaphoreHandle_t done;
    esp_err_t result;
} xz_activation_job_t;

static void xz_activation_worker(void *arg)
{
    xz_activation_job_t *job = arg;
    job->result = esp_xiaozhi_chat_activate(&s_activation_info, NULL);
    xSemaphoreGive(job->done);
    vTaskSuspend(NULL);
}

static mp_obj_t xz_activate(void)
{
    if (!s_activation_pending) {
        mp_raise_msg(&mp_type_RuntimeError, MP_ERROR_TEXT("Xiaozhi activation not pending"));
    }
    StaticSemaphore_t sem;
    xz_activation_job_t job = {.done = xSemaphoreCreateBinaryStatic(&sem), .result = ESP_FAIL};
    TaskHandle_t task = NULL;
    if (!job.done || xTaskCreatePinnedToCoreWithCaps(xz_activation_worker, "xiaozhi_activate", 32768, &job,
                                                     tskIDLE_PRIORITY + 3, &task, 1,
                                                     MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT) != pdPASS) {
        if (job.done) {
            vSemaphoreDelete(job.done);
        }
        mp_raise_msg(&mp_type_MemoryError, MP_ERROR_TEXT("Xiaozhi activation task"));
    }
    xSemaphoreTake(job.done, portMAX_DELAY);
    vTaskDeleteWithCaps(task);
    vSemaphoreDelete(job.done);
    if (job.result == ESP_ERR_TIMEOUT) {
        return mp_const_false;
    }
    if (job.result != ESP_OK) {
        mp_raise_msg_varg(&mp_type_OSError, MP_ERROR_TEXT("Xiaozhi activation error: %s"), esp_err_to_name(job.result));
    }
    esp_xiaozhi_chat_free_info(&s_activation_info);
    memset(&s_activation_info, 0, sizeof(s_activation_info));
    s_activation_pending = false;
    return mp_const_true;
}
static MP_DEFINE_CONST_FUN_OBJ_0(xz_activate_obj, xz_activate);

static mp_obj_t xz_deinit(void)
{
    if (s_activation_pending) {
        esp_xiaozhi_chat_free_info(&s_activation_info);
        memset(&s_activation_info, 0, sizeof(s_activation_info));
        s_activation_pending = false;
    }
    esp_err_t ret = xz_cleanup();
    if (ret != ESP_OK) {
        mp_raise_msg_varg(&mp_type_OSError, MP_ERROR_TEXT("Xiaozhi cleanup error: %s"), esp_err_to_name(ret));
    }
    xz_clear_callbacks();
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(xz_deinit_obj, xz_deinit);

static mp_obj_t xz_listen_start(void)
{
    esp_vision_audio_reap_completed();
    if (esp_vision_audio_sr_busy() || esp_vision_audio_tts_busy() || esp_vision_audio_is_open()) {
        mp_raise_OSError(MP_EBUSY);
    }
    portENTER_CRITICAL(&s_guard);
    bool available = s_chat && s_worker_running && (s_state == XZ_IDLE || s_state == XZ_CONNECTED);
    if (available) {
        s_media_reserved = true;
        s_state = XZ_CONNECTING;
    }
    portEXIT_CRITICAL(&s_guard);
    if (!available) {
        mp_raise_OSError(MP_EBUSY);
    }
    xQueueReset(s_packets);
    s_end = false;
    s_tts_started = false;
    s_begin = true;
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(xz_listen_start_obj, xz_listen_start);

static mp_obj_t xz_listen_stop(void)
{
    if (!s_chat || !s_worker_running) {
        mp_raise_msg(&mp_type_RuntimeError, MP_ERROR_TEXT("Xiaozhi not initialized"));
    }
    if (s_state != XZ_CONNECTING && s_state != XZ_LISTENING) {
        mp_raise_msg(&mp_type_RuntimeError, MP_ERROR_TEXT("Xiaozhi is not listening"));
    }
    s_end = true;
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(xz_listen_stop_obj, xz_listen_stop);

static mp_obj_t xz_state(void)
{
    return MP_OBJ_NEW_SMALL_INT(s_state);
}
static MP_DEFINE_CONST_FUN_OBJ_0(xz_state_obj, xz_state);

static mp_obj_t xz_register_callback(mp_obj_t callback, mp_obj_t *slot)
{
    if (callback != mp_const_none && !mp_obj_is_callable(callback)) {
        mp_raise_TypeError(MP_ERROR_TEXT("callback must be callable or None"));
    }
    *slot = callback;
    return mp_const_none;
}
static mp_obj_t xz_on_state(mp_obj_t callback)
{
    return xz_register_callback(callback, &MP_STATE_PORT(xiaozhi_state_callback));
}
static mp_obj_t xz_on_stt(mp_obj_t callback)
{
    return xz_register_callback(callback, &MP_STATE_PORT(xiaozhi_stt_callback));
}
static mp_obj_t xz_on_tts(mp_obj_t callback)
{
    return xz_register_callback(callback, &MP_STATE_PORT(xiaozhi_tts_callback));
}
static mp_obj_t xz_on_llm(mp_obj_t callback)
{
    return xz_register_callback(callback, &MP_STATE_PORT(xiaozhi_llm_callback));
}
static MP_DEFINE_CONST_FUN_OBJ_1(xz_on_state_obj, xz_on_state);
static MP_DEFINE_CONST_FUN_OBJ_1(xz_on_stt_obj, xz_on_stt);
static MP_DEFINE_CONST_FUN_OBJ_1(xz_on_tts_obj, xz_on_tts);
static MP_DEFINE_CONST_FUN_OBJ_1(xz_on_llm_obj, xz_on_llm);

static mp_obj_t xz_poll(void)
{
    if (!s_events) {
        return mp_const_none;
    }
    xz_event_t event;
    if (xQueueReceive(s_events, &event, 0) != pdTRUE) {
        return mp_const_none;
    }
    mp_obj_t values[] = {mp_obj_new_int(event.type), mp_obj_new_int(event.value),
                         mp_obj_new_str(event.text, strlen(event.text))
                        };
    mp_obj_t callback = MP_OBJ_NULL;
    if (event.type == -1) {
        callback = MP_STATE_PORT(xiaozhi_state_callback);
        if (callback != MP_OBJ_NULL && callback != mp_const_none) {
            mp_call_function_1(callback, values[1]);
        }
    } else if (event.type == ESP_XIAOZHI_CHAT_EVENT_CHAT_TEXT && event.value == ESP_XIAOZHI_CHAT_TEXT_ROLE_USER) {
        callback = MP_STATE_PORT(xiaozhi_stt_callback);
        if (callback != MP_OBJ_NULL && callback != mp_const_none) {
            mp_call_function_1(callback, values[2]);
        }
    } else if (event.type == ESP_XIAOZHI_CHAT_EVENT_CHAT_TTS_STATE) {
        callback = MP_STATE_PORT(xiaozhi_tts_callback);
        if (callback != MP_OBJ_NULL && callback != mp_const_none) {
            const char *state = event.value == ESP_XIAOZHI_CHAT_TTS_STATE_START ? "start" :
                                event.value == ESP_XIAOZHI_CHAT_TTS_STATE_STOP ? "stop" : "sentence_start";
            mp_obj_t state_obj = mp_obj_new_str(state, strlen(state));
            mp_call_function_2(callback, state_obj, event.text[0] ? values[2] : mp_const_none);
        }
    } else if (event.type == ESP_XIAOZHI_CHAT_EVENT_CHAT_EMOJI) {
        callback = MP_STATE_PORT(xiaozhi_llm_callback);
        if (callback != MP_OBJ_NULL && callback != mp_const_none) {
            mp_call_function_2(callback, values[2], mp_const_none);
        }
    }
    return mp_obj_new_tuple(MP_ARRAY_SIZE(values), values);
}
static MP_DEFINE_CONST_FUN_OBJ_0(xz_poll_obj, xz_poll);

static const mp_rom_map_elem_t xz_globals_table[] = {
    {MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_xiaozhiAI)},
    {MP_ROM_QSTR(MP_QSTR_init), MP_ROM_PTR(&xz_init_obj)},
    {MP_ROM_QSTR(MP_QSTR_activate), MP_ROM_PTR(&xz_activate_obj)},
    {MP_ROM_QSTR(MP_QSTR_deinit), MP_ROM_PTR(&xz_deinit_obj)},
    {MP_ROM_QSTR(MP_QSTR_listen_start), MP_ROM_PTR(&xz_listen_start_obj)},
    {MP_ROM_QSTR(MP_QSTR_listen_stop), MP_ROM_PTR(&xz_listen_stop_obj)},
    {MP_ROM_QSTR(MP_QSTR_state), MP_ROM_PTR(&xz_state_obj)},
    {MP_ROM_QSTR(MP_QSTR_poll), MP_ROM_PTR(&xz_poll_obj)},
    {MP_ROM_QSTR(MP_QSTR_on_state), MP_ROM_PTR(&xz_on_state_obj)},
    {MP_ROM_QSTR(MP_QSTR_on_stt), MP_ROM_PTR(&xz_on_stt_obj)},
    {MP_ROM_QSTR(MP_QSTR_on_tts), MP_ROM_PTR(&xz_on_tts_obj)},
    {MP_ROM_QSTR(MP_QSTR_on_llm), MP_ROM_PTR(&xz_on_llm_obj)},
    {MP_ROM_QSTR(MP_QSTR_STATE_IDLE), MP_ROM_INT(XZ_IDLE)},
    {MP_ROM_QSTR(MP_QSTR_STATE_CONNECTING), MP_ROM_INT(XZ_CONNECTING)},
    {MP_ROM_QSTR(MP_QSTR_STATE_CONNECTED), MP_ROM_INT(XZ_CONNECTED)},
    {MP_ROM_QSTR(MP_QSTR_STATE_LISTENING), MP_ROM_INT(XZ_LISTENING)},
    {MP_ROM_QSTR(MP_QSTR_STATE_WAITING), MP_ROM_INT(XZ_WAITING)},
    {MP_ROM_QSTR(MP_QSTR_STATE_SPEAKING), MP_ROM_INT(XZ_SPEAKING)},
    {MP_ROM_QSTR(MP_QSTR_STATE_ERROR), MP_ROM_INT(XZ_ERROR)},
};
static MP_DEFINE_CONST_DICT(xz_globals, xz_globals_table);
const mp_obj_module_t mp_module_xiaozhi = {.base = {&mp_type_module}, .globals = (mp_obj_dict_t *) &xz_globals};
MP_REGISTER_MODULE(MP_QSTR_xiaozhiAI, mp_module_xiaozhi);
