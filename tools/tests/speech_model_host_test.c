/* SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0 */
#include <assert.h>
#include <stdlib.h>
#include <string.h>
#include "speech_model.h"
#include "esp_partition.h"

static esp_partition_t part = {0x40, 4096};
static int missing, alloc_fail, read_fail, hash_fail, corrupt, map_fail, unmapped;
static uint8_t mapped[100];

const esp_partition_t *esp_partition_find_first(int type, int subtype, const char *label)
{
    assert(type == ESP_PARTITION_TYPE_DATA && subtype == ESP_PARTITION_SUBTYPE_ANY);
    assert(strcmp(label, "srmodel") == 0);
    return missing ? NULL : &part;
}
void *heap_caps_malloc(size_t size, unsigned int caps)
{
    assert(caps == 3);
    return alloc_fail ? NULL : malloc(size);
}
esp_err_t esp_partition_read(const esp_partition_t *partition, size_t offset, void *data, size_t size)
{
    assert(partition == &part && offset == 0 && size == 100);
    if (read_fail) {
        return 42;
    }
    memset(data, 7, size);
    return ESP_OK;
}
esp_err_t esp_partition_mmap(const esp_partition_t *partition, size_t offset, size_t size, int flags,
                             const void **output, esp_partition_mmap_handle_t *handle)
{
    assert(partition == &part && offset == 0 && size == 100 && flags == ESP_PARTITION_MMAP_DATA);
    if (map_fail) {
        return 43;
    }
    memset(mapped, 7, sizeof(mapped));
    *output = mapped;
    *handle = 9;
    return ESP_OK;
}
void esp_partition_munmap(esp_partition_mmap_handle_t handle)
{
    assert(handle == 9);
    unmapped++;
}
int psa_crypto_init(void)
{
    return hash_fail ? -1 : 0;
}
int psa_hash_compute(int algorithm, const uint8_t *data, size_t size, uint8_t *output, size_t capacity, size_t *length)
{
    assert(algorithm == 1 && data[0] == 7 && size == 100 && capacity == 32);
    memset(output, corrupt ? 2 : 1, 32);
    *length = 32;
    return 0;
}
int main(void)
{
    uint8_t digest[32], *output = NULL;
    memset(digest, 1, sizeof(digest));
    assert(esp_vision_speech_model_load("srmodel", 100, digest, &output) == ESP_OK);
    assert(output && output[0] == 7);
    free(output);
    missing = 1;
    assert(esp_vision_speech_model_load("srmodel", 100, digest, &output) == ESP_ERR_NOT_FOUND && !output);
    missing = 0; part.size = 8192;
    assert(esp_vision_speech_model_load("srmodel", 100, digest, &output) == ESP_ERR_NOT_FOUND && !output);
    part.size = 4096; part.subtype = 0x41;
    assert(esp_vision_speech_model_load("srmodel", 100, digest, &output) == ESP_ERR_NOT_FOUND && !output);
    part.subtype = 0x40; alloc_fail = 1;
    assert(esp_vision_speech_model_load("srmodel", 100, digest, &output) == ESP_ERR_NO_MEM && !output);
    alloc_fail = 0; read_fail = 1;
    assert(esp_vision_speech_model_load("srmodel", 100, digest, &output) == 42 && !output);
    read_fail = 0; hash_fail = 1;
    assert(esp_vision_speech_model_load("srmodel", 100, digest, &output) == ESP_ERR_INVALID_CRC && !output);
    hash_fail = 0; corrupt = 1;
    assert(esp_vision_speech_model_load("srmodel", 100, digest, &output) == ESP_ERR_INVALID_CRC && !output);
    const void *view = NULL;
    esp_partition_mmap_handle_t mapping = 0;
    assert(esp_vision_speech_model_map("srmodel", 100, digest, &view, &mapping) == ESP_ERR_INVALID_CRC);
    assert(!view && unmapped == 1);
    corrupt = 0; map_fail = 1;
    assert(esp_vision_speech_model_map("srmodel", 100, digest, &view, &mapping) == 43 && !view);
    map_fail = 0;
    assert(esp_vision_speech_model_map("srmodel", 100, digest, &view, &mapping) == ESP_OK);
    assert(view == mapped && mapping == 9 && unmapped == 1);
    esp_partition_munmap(mapping);
    assert(unmapped == 2);
    return 0;
}
