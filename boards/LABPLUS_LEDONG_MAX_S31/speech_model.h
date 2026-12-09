/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0
 */
#pragma once

#include <stddef.h>
#include <stdint.h>
#include "esp_err.h"
#include "esp_partition.h"

/* On success, the caller owns the returned PSRAM buffer. */
esp_err_t esp_vision_speech_model_load(const char *label, size_t size,
                                       const uint8_t digest[32], uint8_t **output);

/* On success, the caller must unmap the model after its last use. */
esp_err_t esp_vision_speech_model_map(const char *label, size_t size,
                                      const uint8_t digest[32], const void **output,
                                      esp_partition_mmap_handle_t *handle);
