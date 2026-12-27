// SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
// SPDX-License-Identifier: Apache-2.0
#include "lpui.h"
#include <math.h>
#include <string.h>

static inline int smaller(int a, int b)
{
    return a < b ? a : b;
}

static inline int larger(int a, int b)
{
    return a > b ? a : b;
}

uint32_t lpui_merge(lpui_rect_t *r, const lpui_rect_t *regions, unsigned count)
{
    uint32_t merged = 0;
    for (unsigned i = 0; i < count;) {
        unsigned bit = 1u << i;
        const lpui_rect_t b = regions[i++];
        if ((merged & bit) || r->x > b.x + b.w + 1 || b.x > r->x + r->w + 1 ||
                r->y > b.y + b.h + 1 || b.y > r->y + r->h + 1) {
            continue;
        }
        int x = smaller(r->x, b.x);
        int y = smaller(r->y, b.y);
        int w = larger(r->x + r->w, b.x + b.w) - x;
        int h = larger(r->y + r->h, b.y + b.h) - y;
        if (w * h <= r->w * r->h + b.w * b.h + 64) {
            *r = (lpui_rect_t) {
                x, y, w, h
            };
            merged |= bit;
            i = 0;
        }
    }
    return merged;
}

static inline uint16_t blend(uint16_t a, uint16_t b, unsigned opacity)
{
    if (opacity == 255 || a == b) {
        return b;
    }
    unsigned inv = 255 - opacity;
    unsigned red = ((a >> 11) * inv + (b >> 11) * opacity + 127) / 255;
    unsigned green = (((a >> 5) & 63) * inv + ((b >> 5) & 63) * opacity + 127) / 255;
    unsigned blue = ((a & 31) * inv + (b & 31) * opacity + 127) / 255;
    return (red << 11) | (green << 5) | blue;
}

void lpui_box(uint16_t *pixels, int width, int height, lpui_rect_t b,
              uint16_t top, uint16_t bottom, int radius, int alpha, int shadow)
{
    int w = b.w - 2 * shadow;
    int h = b.h - 2 * shadow;
    if (w <= 0 || h <= 0 || !alpha) {
        return;
    }
    radius = smaller(radius, smaller(w, h) / 2);
    int left = b.x + shadow;
    int upper = b.y + shadow;
    int start = larger(0, b.x);
    int end = smaller(width, b.x + b.w);
    int last = smaller(height, b.y + b.h);
    // Pixel centers in half-pixels. Only rounded corners and the fading
    // shadow need a distance calculation. The interior is a solid scanline.
    int inner = larger(0, 2 * radius - 1);
    int outer = 2 * (radius + shadow) + 1;
    for (int y = larger(0, b.y); y < last; ++y) {
        uint16_t *row = pixels + y * width;
        int t = smaller(h - 1, larger(0, y - upper));
        uint16_t color = top == bottom || h == 1 ? top : blend(top, bottom, t * 255 / (h - 1));
        if (!radius && !shadow && alpha == 255) {
            for (int x = start; x < end; ++x) {
                row[x] = color;
            }
            continue;
        }
        int dy = larger(0, 2 * (radius - smaller(y - upper, upper + h - 1 - y)) - 1);
        for (int x = start; x < end; ++x) {
            int dx = larger(0, 2 * (radius - smaller(x - left, left + w - 1 - x)) - 1);
            int d2 = dx * dx + dy * dy;
            if (d2 <= inner * inner) {
                row[x] = alpha == 255 ? color : blend(row[x], color, alpha);
            } else if (d2 < outer * outer) {
                float outside = (sqrtf((float)d2) - 2 * radius + 1) * 0.5f;
                if (shadow) {
                    float falloff = 1 - outside / (shadow + 1);
                    row[x] = blend(row[x], 0, (int)(alpha * 0.5f * falloff * falloff));
                }
                if (outside < 1) {
                    row[x] = blend(row[x], color, (int)(alpha * (1 - outside)));
                }
            }
        }
    }
}

void lpui_blit(uint16_t *dst, int pitch, const uint16_t *src, int stride, int w, int h, int alpha)
{
    for (int y = 0; y < h; ++y) {
        if (alpha == 255) {
            memcpy(dst + y * pitch, src + y * stride, w * sizeof(*src));
        } else {
            for (int x = 0; x < w; ++x) {
                int i = y * pitch + x;
                dst[i] = blend(dst[i], src[y * stride + x], alpha);
            }
        }
    }
}
