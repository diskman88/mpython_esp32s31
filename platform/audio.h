/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 *
 * SPDX-License-Identifier: Apache-2.0
 */
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include "esp_err.h"

esp_err_t esp_vision_audio_init(bool record);
/* Recognition with a spoken prompt keeps the paired RX/TX channels open. */
esp_err_t esp_vision_audio_init_duplex(void);
esp_err_t esp_vision_audio_restart_capture(void);
bool esp_vision_audio_is_open(void);
void esp_vision_audio_deinit(void);
void esp_vision_audio_player_idle(void);
void esp_vision_audio_release_idle(void);
esp_err_t esp_vision_audio_transfer(void *data, size_t size, bool record);
esp_err_t esp_vision_audio_volume(int value);
