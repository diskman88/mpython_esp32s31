// SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
// SPDX-License-Identifier: Apache-2.0
#pragma once

#include <stdint.h>

typedef struct {
    int x, y, w, h;
} lpui_rect_t;

// Coordinates and extents are nonnegative, at most 32767 including the far edge.
uint32_t lpui_merge(lpui_rect_t *rect, const lpui_rect_t *regions, unsigned count);

// Draw inside a clipped RGB565 surface. Shadow space is reserved inside bounds.
void lpui_box(uint16_t *pixels, int width, int height, lpui_rect_t bounds,
              uint16_t top, uint16_t bottom, int radius, int alpha, int shadow);

// The caller validates source/destination bounds and non-overlapping images.
void lpui_blit(uint16_t *dst, int pitch, const uint16_t *src, int stride, int w, int h, int alpha);
