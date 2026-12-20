/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0
 */
#pragma once

#include <stdint.h>
#include "audio.h"

int esp_vision_audio_output_volume(void);
void esp_vision_audio_reap_completed(void);

#ifdef ESP_VISION_ENABLE_AUDIO_SPEECH
bool esp_vision_audio_sr_busy(void);
bool esp_vision_audio_tts_busy(void);
void esp_vision_audio_sr_reset(void);
void esp_vision_audio_tts_reset(void);
void esp_vision_audio_tts_ensure(void);
esp_err_t esp_vision_audio_render_prompt(const char *text, int16_t **pcm, size_t *samples);
#else
static inline bool esp_vision_audio_sr_busy(void)
{
    return false;
}
static inline bool esp_vision_audio_tts_busy(void)
{
    return false;
}
#endif

#ifdef ESP_VISION_ENABLE_XIAOZHI
bool esp_vision_xiaozhi_audio_busy(void);
bool esp_vision_xiaozhi_reset(void);
#else
static inline bool esp_vision_xiaozhi_audio_busy(void)
{
    return false;
}
#endif
