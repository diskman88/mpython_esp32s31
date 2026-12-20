/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0
 */
#pragma once

#include <stddef.h>
#include <stdint.h>
#include "esp_err.h"

typedef size_t (*speech_model_read_fn)(void *stream, uint8_t *data, size_t size);

/* On success, the caller owns the returned PSRAM buffer. */
esp_err_t esp_vision_speech_model_load(void *stream, speech_model_read_fn reader, size_t size,
                                       const uint8_t digest[32], uint8_t **output);
