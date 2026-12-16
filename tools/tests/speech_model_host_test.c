/* SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0 */
#include <assert.h>
#include <stdlib.h>
#include <string.h>
#include "speech_model.h"

static int alloc_fail, hash_fail, corrupt;
static size_t fail_read;

static size_t read_model(void *stream, uint8_t *data, size_t size)
{
    if (fail_read == size) {
        return SIZE_MAX;
    }
    size_t *remaining = stream;
    size_t count = *remaining < size ? *remaining : size;
    memset(data, 7, count);
    *remaining -= count;
    return count;
}

void *heap_caps_malloc(size_t size, unsigned int caps)
{
    assert(caps == 3);
    return alloc_fail ? NULL : malloc(size);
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
static void check(size_t available, esp_err_t expected)
{
    uint8_t digest[32], *output = digest;
    memset(digest, 1, sizeof(digest));
    assert(esp_vision_speech_model_load(&available, read_model, 100, digest, &output) == expected);
    if (expected == ESP_OK) {
        assert(output && output[99] == 7);
        free(output);
    } else {
        assert(output == NULL);
    }
}

int main(void)
{
    check(100, ESP_OK);
    check(0, ESP_ERR_INVALID_SIZE);
    check(99, ESP_ERR_INVALID_SIZE);
    check(101, ESP_ERR_INVALID_SIZE);
    alloc_fail = 1;
    check(100, ESP_ERR_NO_MEM);
    alloc_fail = 0;
    fail_read = 100;
    check(100, ESP_FAIL);
    fail_read = 1;
    check(100, ESP_FAIL);
    fail_read = 0;
    hash_fail = 1;
    check(100, ESP_ERR_INVALID_CRC);
    hash_fail = 0;
    corrupt = 1;
    check(100, ESP_ERR_INVALID_CRC);
    return 0;
}
