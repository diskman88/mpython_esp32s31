/* SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0 */
#pragma once
#include <stdint.h>

typedef struct {
    const uint8_t *bitmap;
    int width, height, x_offset, y_offset, advance;
} esp_vision_glyph_t;

/* The 22-pixel font has a 41-pixel line height and 12-pixel baseline. */
#define ESP_VISION_FONT_LINE_HEIGHT 41
#define ESP_VISION_FONT_BASELINE 12
int esp_vision_font_lookup(uint32_t code, esp_vision_glyph_t *out);
