/* SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0 */
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#ifndef CMSIS_MCU_H
#define CMSIS_MCU_H "cmsis_compiler.h"
#endif
#include "imlib.h"

typedef struct {
    int x, y;
} esp_vision_point_t;
void esp_vision_draw_polygon(image_t *img, const esp_vision_point_t *points, size_t count, int color, bool fill);
void esp_vision_draw_round_rect(image_t *img, int x, int y, int w, int h, int radius, int color, bool fill);
void esp_vision_draw_circle_quadrants(image_t *img, int x, int y, int radius, int mask, int color);

#if ESP_VISION_ENABLE_LVGL_EXPERIMENTAL
// Version 5-L, one byte-mode segment.
#define ESP_VISION_QR_MAX_BYTES 106
bool esp_vision_draw_qrcode(image_t *img, int x, int y, const uint8_t *data, size_t len, int scale);
#endif
