/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0
 */
#include "speech_model.h"

#include <stdbool.h>
#include <stdlib.h>
#include <string.h>
#include "esp_heap_caps.h"
#include "psa/crypto.h"

static bool speech_model_valid(const void *data, size_t size, const uint8_t digest[32])
{
    uint8_t actual[32];
    size_t actual_size = 0;
    return psa_crypto_init() == PSA_SUCCESS &&
           psa_hash_compute(PSA_ALG_SHA_256, data, size, actual, sizeof(actual), &actual_size) == PSA_SUCCESS &&
           actual_size == sizeof(actual) && memcmp(actual, digest, sizeof(actual)) == 0;
}

esp_err_t esp_vision_speech_model_load(void *stream, speech_model_read_fn reader, size_t size,
                                       const uint8_t digest[32], uint8_t **output)
{
    *output = NULL;
    uint8_t *data = heap_caps_malloc(size, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!data) {
        return ESP_ERR_NO_MEM;
    }
    uint8_t extra;
    size_t count = reader(stream, data, size);
    size_t tail = count == size ? reader(stream, &extra, 1) : 0;
    if (count == SIZE_MAX || tail == SIZE_MAX) {
        free(data);
        return ESP_FAIL;
    }
    if (count != size || tail != 0) {
        free(data);
        return ESP_ERR_INVALID_SIZE;
    }
    if (!speech_model_valid(data, size, digest)) {
        free(data);
        return ESP_ERR_INVALID_CRC;
    }
    *output = data;
    return ESP_OK;
}
