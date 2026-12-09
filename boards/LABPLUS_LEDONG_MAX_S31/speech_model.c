/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0
 */
#include "speech_model.h"

#include <stdbool.h>
#include <stdlib.h>
#include <string.h>
#include "esp_heap_caps.h"
#include "esp_partition.h"
#include "psa/crypto.h"

static const esp_partition_t *speech_model_partition(const char *label, size_t size)
{
    const esp_partition_t *partition = esp_partition_find_first(ESP_PARTITION_TYPE_DATA,
                                                                ESP_PARTITION_SUBTYPE_ANY, label);
    size_t partition_size = (size + 4095U) & ~(size_t)4095U;
    return partition && partition->subtype == 0x40 && partition->size == partition_size ? partition : NULL;
}

static bool speech_model_valid(const void *data, size_t size, const uint8_t digest[32])
{
    uint8_t actual[32];
    size_t actual_size = 0;
    return psa_crypto_init() == PSA_SUCCESS &&
           psa_hash_compute(PSA_ALG_SHA_256, data, size, actual, sizeof(actual), &actual_size) == PSA_SUCCESS &&
           actual_size == sizeof(actual) && memcmp(actual, digest, sizeof(actual)) == 0;
}

esp_err_t esp_vision_speech_model_load(const char *label, size_t size,
                                       const uint8_t digest[32], uint8_t **output)
{
    *output = NULL;
    const esp_partition_t *partition = speech_model_partition(label, size);
    if (!partition) {
        return ESP_ERR_NOT_FOUND;
    }
    uint8_t *data = heap_caps_malloc(size, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!data) {
        return ESP_ERR_NO_MEM;
    }
    esp_err_t result = esp_partition_read(partition, 0, data, size);
    if (result == ESP_OK && !speech_model_valid(data, size, digest)) {
        result = ESP_ERR_INVALID_CRC;
    }
    if (result != ESP_OK) {
        free(data);
        return result;
    }
    *output = data;
    return ESP_OK;
}

esp_err_t esp_vision_speech_model_map(const char *label, size_t size,
                                      const uint8_t digest[32], const void **output,
                                      esp_partition_mmap_handle_t *handle)
{
    *output = NULL;
    const esp_partition_t *partition = speech_model_partition(label, size);
    if (!partition) {
        return ESP_ERR_NOT_FOUND;
    }
    const void *data = NULL;
    esp_partition_mmap_handle_t mapping;
    esp_err_t result = esp_partition_mmap(partition, 0, size, ESP_PARTITION_MMAP_DATA, &data, &mapping);
    if (result != ESP_OK) {
        return result;
    }
    if (!speech_model_valid(data, size, digest)) {
        esp_partition_munmap(mapping);
        return ESP_ERR_INVALID_CRC;
    }
    *handle = mapping;
    *output = data;
    return ESP_OK;
}
