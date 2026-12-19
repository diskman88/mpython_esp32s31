/* SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0 */
#include "esp_vision_shapes.h"

void esp_vision_draw_circle_quadrants(image_t *img, int cx, int cy, int radius, int mask, int color)
{
    int x = 0, y = radius, error = 1 - radius;
    while (x <= y) {
        if (mask & 1) {
            imlib_set_pixel(img, cx - x, cy - y, color);
            imlib_set_pixel(img, cx - y, cy - x, color);
        }
        if (mask & 2) {
            imlib_set_pixel(img, cx + x, cy - y, color);
            imlib_set_pixel(img, cx + y, cy - x, color);
        }
        if (mask & 4) {
            imlib_set_pixel(img, cx + x, cy + y, color);
            imlib_set_pixel(img, cx + y, cy + x, color);
        }
        if (mask & 8) {
            imlib_set_pixel(img, cx - x, cy + y, color);
            imlib_set_pixel(img, cx - y, cy + x, color);
        }
        x++;
        if (error < 0) {
            error += 2 * x + 1;
        } else {
            y--;
            error += 2 * (x - y) + 1;
        }
    }
}

void esp_vision_draw_polygon(image_t *img, const esp_vision_point_t *p, size_t n, int color, bool fill)
{
    if (fill) {
        for (int y = 0; y < img->h; y++) {
            int nodes[64];
            size_t count = 0;
            for (size_t i = 0, j = n - 1; i < n; j = i++) {
                int y0 = p[j].y, y1 = p[i].y;
                if ((y0 <= y && y < y1) || (y1 <= y && y < y0)) {
                    int64_t dx = (int64_t)(y - y0) * (p[i].x - p[j].x);
                    int x = p[j].x + dx / (y1 - y0);
                    size_t k = count++;
                    while (k && nodes[k - 1] > x) {
                        nodes[k] = nodes[k - 1];
                        k--;
                    }
                    nodes[k] = x;
                }
            }
            for (size_t i = 0; i + 1 < count; i += 2) {
                int left = nodes[i] < 0 ? 0 : nodes[i];
                int right = nodes[i + 1] >= img->w ? img->w - 1 : nodes[i + 1];
                for (int x = left; x <= right; x++) {
                    imlib_set_pixel(img, x, y, color);
                }
            }
        }
    }
    for (size_t i = 0; i < n; i++) {
        size_t j = (i + 1) % n;
        imlib_draw_line(img, p[i].x, p[i].y, p[j].x, p[j].y, color, 1);
    }
}

static bool inside_round_rect(int x, int y, int w, int h, int r)
{
    if (x < 0 || y < 0 || x >= w || y >= h) {
        return false;
    }
    int dx = x < r ? r - 1 - x : (x >= w - r ? x - (w - r) : 0);
    int dy = y < r ? r - 1 - y : (y >= h - r ? y - (h - r) : 0);
    return (int64_t)dx * dx + (int64_t)dy * dy <= (int64_t)r * r;
}

void esp_vision_draw_round_rect(image_t *img, int x, int y, int w, int h, int r, int color, bool fill)
{
    int64_t right = (int64_t)x + w, bottom = (int64_t)y + h;
    int left = x < 0 ? 0 : x, top = y < 0 ? 0 : y;
    int end_x = right > img->w ? img->w : (int)right;
    int end_y = bottom > img->h ? img->h : (int)bottom;
    for (int py = top; py < end_y; py++) for (int px = left; px < end_x; px++) {
            int dx = px - x, dy = py - y;
            if (inside_round_rect(dx, dy, w, h, r) &&
                    (fill || !inside_round_rect(dx - 1, dy - 1, w - 2, h - 2, r > 0 ? r - 1 : 0))) {
                imlib_set_pixel(img, px, py, color);
            }
        }
}

#if ESP_VISION_ENABLE_LVGL_EXPERIMENTAL
#include <string.h>
#include "src/libs/qrcode/qrcodegen.h"

bool esp_vision_draw_qrcode(image_t *img, int x, int y, const uint8_t *data, size_t len, int scale)
{
    // Reuse LVGL's standalone encoder without creating a widget or owning the LCD.
    enum { max_version = 5, margin = 4 };
    uint8_t scratch[qrcodegen_BUFFER_LEN_FOR_VERSION(max_version)];
    uint8_t qr[sizeof(scratch)];
    if (len > ESP_VISION_QR_MAX_BYTES || x < 0 || y < 0 || x >= img->w || y >= img->h || scale <= 0) {
        return false;
    }
    memcpy(scratch, data, len);
    if (!qrcodegen_encodeBinary(scratch, len, qr, qrcodegen_Ecc_LOW, 1, max_version, qrcodegen_Mask_AUTO, false)) {
        return false;
    }
    int size = qrcodegen_getSize(qr);
    int modules = size + 2 * margin;
    // Check space for the quiet zone before multiplying or changing any pixels.
    if (scale > (img->w - x) / modules || scale > (img->h - y) / modules) {
        return false;
    }
    int side = modules * scale;
    int white = img->pixfmt == PIXFORMAT_RGB565 ? 0xffff : (img->pixfmt == PIXFORMAT_GRAYSCALE ? 255 : 1);
    imlib_draw_rectangle(img, x, y, side, side, white, 1, true);
    for (int row = 0; row < size; row++) {
        for (int col = 0; col < size; col++) {
            if (qrcodegen_getModule(qr, col, row)) {
                imlib_draw_rectangle(img, x + (col + margin) * scale, y + (row + margin) * scale,
                                     scale, scale, 0, 1, true);
            }
        }
    }
    return true;
}
#endif
