/* SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0 */
#pragma once
#include <stdint.h>

typedef struct {
    const uint8_t *bitmap;
    int width, height, x_offset, y_offset, advance;
} esp_vision_glyph_t;

int esp_vision_font_lookup(uint32_t code, esp_vision_glyph_t *out);
