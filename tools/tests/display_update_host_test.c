/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 *
 * SPDX-License-Identifier: Apache-2.0
 */

#include <assert.h>
#include <stdlib.h>
#include <string.h>

#define MALLOC_CAP_DMA 8
#define ESP_IDF_VERSION_VAL(major, minor, patch) ((major) * 10000 + (minor) * 100 + (patch))
#define ESP_VISION_LCD_WIDTH 320
#define ESP_VISION_LCD_HEIGHT 240
typedef void *esp_lcd_panel_handle_t;
typedef void *esp_lcd_panel_io_handle_t;
#include "../../platform/display.h"

#define PIXFORMAT_RGB565 2
#define IMAGE_HINT_BLACK_BACKGROUND 1
struct image {
    int32_t w, h;
    uint32_t pixfmt, size;
    uint8_t *data;
};
struct rectangle {
    int16_t x, y, w, h;
};

enum { W = ESP_VISION_LCD_WIDTH, H = ESP_VISION_LCD_HEIGHT };
static uint16_t panel[H][W], expected[H][W], source[H][W];
// The optional size field is zero for many uncompressed imlib images.
static image_t img = {W, H, PIXFORMAT_RGB565, 0, (uint8_t *)source};
static int draws, transferred, fail_draw, allocations, blits;
static bool fail_drain, fail_alloc;
static rectangle_t window;
static const uint16_t *pending;
static int stride;
static uint16_t first_pixel;

static void complete_transfer(void)
{
    assert(pending && pending[0] == first_pixel);
    for (int row = 0; row < window.h; ++row) {
        memcpy(&panel[window.y + row][window.x], pending + row * stride, window.w * sizeof(*pending));
    }
    pending = NULL;
}

static esp_err_t draw(void *handle, int x, int y, int end_x, int end_y, const void *data, int pitch)
{
    image_t capture;
    assert(esp_vision_display_get_frame(&capture) == ESP_ERR_INVALID_STATE);
    assert(handle == panel && !pending && data);
    assert(0 <= x && x < end_x && end_x <= W && 0 <= y && y < end_y && end_y <= H);
    window = (rectangle_t) {
        x, y, end_x - x, end_y - y
    };
    int pixels = window.w * window.h;
    transferred += pixels;
    pending = data;
    first_pixel = pending[0];
    stride = pitch;
    if (ESP_VISION_LCD_SINGLE_RGB565_FB) {
        complete_transfer();
    } else if (window.w < W) {
        assert(pixels * sizeof(*pending) <= 4092);
    }
    // An error may still leave the color buffer borrowed by DMA.
    return ++draws == fail_draw ? ESP_FAIL : ESP_OK;
}

static esp_err_t esp_lcd_panel_draw_bitmap(void *handle, int x, int y, int end_x, int end_y, const void *data)
{
    return draw(handle, x, y, end_x, end_y, data, end_x - x);
}

#if ESP_IDF_VERSION >= ESP_IDF_VERSION_VAL(6, 1, 0)
static bool unsupported;
static int strided_draws;

static esp_err_t esp_lcd_panel_draw_bitmap_2d(void *handle, int x, int y, int ex, int ey, const void *data,
                                              size_t w, size_t h, int sx, int sy, int sex, int sey)
{
    assert(ESP_VISION_LCD_SINGLE_RGB565_FB && w == W && h == H);
    assert(x == sx && y == sy && ex == sex && ey == sey);
    ++strided_draws;
    if (unsupported) {
        return ESP_ERR_NOT_SUPPORTED;
    }
    return draw(handle, x, y, ex, ey, (const uint16_t *)data + sy * w + sx, w);
}
#endif

static esp_err_t esp_lcd_panel_io_tx_param(void *io, int cmd, const void *data, size_t size)
{
    assert(io == &window && cmd == -1 && !data && !size && pending && *pending == first_pixel);
    if (fail_drain) {
        return ESP_ERR_TIMEOUT;
    }
    complete_transfer();
    return ESP_OK;
}

static esp_err_t esp_lcd_panel_disp_on_off(void *handle, bool on)
{
    (void)on;
    assert(handle == panel);
    return ESP_OK;
}

#if ESP_VISION_LCD_SINGLE_RGB565_FB
static esp_err_t esp_lcd_rgb_panel_get_frame_buffer(void *handle, unsigned count, void **out)
{
    assert(handle == panel && count == 1);
    *out = panel;
    return ESP_OK;
}
#endif

// Exercise the original offset/scaling path separately from the direct copy.
static void imlib_draw_image(image_t *dst, image_t *src, int x, int y, float sx, float sy, rectangle_t *roi, ...)
{
    assert(x == 2 && y == 3 && sx == 0.5f && sy == 0.5f && roi->w == W && roi->h == H);
    assert(!memcmp(dst->data, expected, sizeof(expected)));
    ++blits;
    memcpy(dst->data + (y * W + x) * sizeof(uint16_t), src->data, sizeof(uint16_t));
}

#include "../../platform/display.c"

esp_err_t esp_vision_board_display_init_panel(uint32_t w, uint32_t h, void **io, void **handle)
{
    assert(w == W && h == H);
    *io = ESP_VISION_LCD_SINGLE_RGB565_FB ? NULL : &window;
    *handle = panel;
    return ESP_OK;
}

void esp_vision_board_display_deinit_panel(void *io, void *handle)
{
    (void)io;
    assert(handle == panel && !pending);
}

esp_err_t esp_vision_board_display_backlight_init(void)
{
    return ESP_OK;
}

void esp_vision_board_display_set_backlight(uint32_t backlight)
{
    (void)backlight;
}

void *esp_vision_memory_aligned_alloc(size_t alignment, size_t size, uint32_t caps)
{
    (void)alignment;
    (void)caps;
    if (fail_alloc) {
        return NULL;
    }
    ++allocations;
    return malloc(size);
}

void *esp_vision_memory_aligned_alloc_caps(size_t alignment, size_t size, uint32_t caps)
{
    return esp_vision_memory_aligned_alloc(alignment, size, caps);
}

void heap_caps_free(void *ptr)
{
    assert(!pending);
    if (ptr) {
        --allocations;
        free(ptr);
    }
}

static void check_frame(void)
{
    image_t capture;
    assert(!pending && memcmp(panel, expected, sizeof(panel)) == 0);
    assert(esp_vision_display_get_frame(&capture) == ESP_OK);
    assert(capture.w == W && capture.h == H && capture.pixfmt == PIXFORMAT_RGB565);
    assert(capture.size == sizeof(expected) && memcmp(capture.data, expected, sizeof(expected)) == 0);
}

static void update(const rectangle_t *regions, size_t count)
{
    int pixels = 0;
    for (size_t i = 0; i < count; ++i) {
        rectangle_t r = regions[i];
        pixels += r.w * r.h;
        for (int y = r.y; y < r.y + r.h; ++y) {
            for (int x = r.x; x < r.x + r.w; ++x) {
                expected[y][x] = source[y][x];
            }
        }
    }
    transferred = 0;
    assert(esp_vision_display_update(&img, regions, count) == ESP_OK);
    assert(transferred == pixels);
    check_frame();
}

static void check_invalid_arguments(void)
{
    int before = draws;
    rectangle_t batch[ESP_VISION_DISPLAY_MAX_REGIONS + 1];
    for (int i = 0; i <= ESP_VISION_DISPLAY_MAX_REGIONS; ++i) {
        batch[i] = (rectangle_t) {
            i, 0, 1, 1
        };
    }
    assert(esp_vision_display_update(NULL, batch, 1) == ESP_ERR_INVALID_ARG);
    assert(esp_vision_display_update(&img, NULL, 1) == ESP_ERR_INVALID_ARG);
    assert(esp_vision_display_update(&img, batch, 0) == ESP_ERR_INVALID_ARG);
    assert(esp_vision_display_update(&img, batch, ESP_VISION_DISPLAY_MAX_REGIONS + 1) == ESP_ERR_INVALID_ARG);
    image_t bad = img;
    bad.w--;
    assert(esp_vision_display_update(&bad, batch, 1) == ESP_ERR_INVALID_ARG);
    bad = img;
    bad.h++;
    assert(esp_vision_display_update(&bad, batch, 1) == ESP_ERR_INVALID_ARG);
    bad = img;
    bad.pixfmt = 0;
    assert(esp_vision_display_update(&bad, batch, 1) == ESP_ERR_INVALID_ARG);
    bad = img;
    bad.data = NULL;
    assert(esp_vision_display_update(&bad, batch, 1) == ESP_ERR_INVALID_ARG);
    const rectangle_t invalid[] = {
        {-1, 0, 1, 1}, {0, -1, 1, 1}, {0, 0, 0, 1}, {0, 0, 1, -1},
        {W - 1, 0, 2, 1}, {0, H - 1, 1, 2},
    };
    for (size_t i = 0; i < sizeof(invalid) / sizeof(*invalid); ++i) {
        batch[1] = invalid[i];
        assert(esp_vision_display_update(&img, batch, 2) == ESP_ERR_INVALID_ARG);
    }
    assert(draws == before);
    check_frame();
}

static void pattern(int seed)
{
    for (int y = 0; y < H; ++y) {
        for (int x = 0; x < W; ++x) {
            source[y][x] = seed + y * W + x;
        }
    }
}

int main(void)
{
    const rectangle_t regions[] = {{7, 5, 275, 39}, {W - 1, H - 1, 1, 1}, {0, 60, W, 11}};
    image_t capture;
    assert(esp_vision_display_update(&img, regions, 1) == ESP_ERR_INVALID_STATE);
    assert(esp_vision_display_init(0, 0, 70) == ESP_OK);
    check_frame();
    pattern(1);
    check_invalid_arguments();
    // Without the optional packing buffer narrow updates still work, one row at a time.
    fail_alloc = true;
    update(regions, 1);
    fail_alloc = false;
    int before = draws;
    update(regions + 2, 1);
    assert(draws == before + 1 && allocations == 1);
    pattern(0x5a00);
    update(regions, 3);
#if ESP_IDF_VERSION >= ESP_IDF_VERSION_VAL(6, 1, 0)
    if (ESP_VISION_LCD_SINGLE_RGB565_FB) {
        assert(strided_draws > 0 && allocations == 1);
        unsupported = true;
    }
#endif
    pattern(0xa500);
    rectangle_t batch[16];
    assert(ESP_VISION_DISPLAY_MAX_REGIONS == 16);
    for (int i = 0; i < 16; ++i) {
        batch[i] = (rectangle_t) {
            2 * i, 0, 1, 3
        };
    }
    update(batch, 16);
    assert(allocations == (ESP_VISION_LCD_SINGLE_RGB565_FB ? 2 : 3));
    fail_draw = draws + 2;
    assert(esp_vision_display_update(&img, regions, 3) == ESP_FAIL);
    assert(!pending && draws == fail_draw);
    assert(esp_vision_display_get_frame(&capture) == ESP_ERR_INVALID_STATE);
    assert(esp_vision_display_update(&img, regions, 1) == ESP_ERR_INVALID_STATE);
    assert(esp_vision_display_write(&img, NULL) == ESP_OK);
    assert(!blits);
    memcpy(expected, source, sizeof(expected));
    check_frame();
    esp_vision_display_draw_config_t scaled = {.x = 2, .y = 3, .x_scale = 0.5f, .y_scale = 0.5f};
    memset(expected, 0, sizeof(expected));
    assert(esp_vision_display_write(&img, &scaled) == ESP_OK && blits == 1);
    expected[3][2] = source[0][0];
    check_frame();
    if (!ESP_VISION_LCD_SINGLE_RGB565_FB) {
        fail_drain = true;
        assert(esp_vision_display_update(&img, regions, 1) == ESP_ERR_TIMEOUT);
        assert(esp_vision_display_get_frame(&capture) == ESP_ERR_INVALID_STATE);
        assert(esp_vision_display_clear(false) == ESP_ERR_TIMEOUT && pending);
        fail_drain = false;
        assert(esp_vision_display_clear(false) == ESP_OK);
        memset(expected, 0, sizeof(expected));
        check_frame();
        fail_drain = true;
        assert(esp_vision_display_update(&img, regions, 1) == ESP_ERR_TIMEOUT && pending);
        fail_drain = false;
    }
    esp_vision_display_deinit();
    assert(!allocations && !pending);

    // The GC owns this canvas. No driver framebuffer allocation or free.
    assert(esp_vision_display_init_shared(&source[0][0], 70) == ESP_OK);
    assert(!allocations && !pending);
    assert(esp_vision_display_init_shared(&source[0][0], 70) == ESP_ERR_INVALID_STATE);
    assert(esp_vision_display_get_frame(&capture) == ESP_OK && capture.data == img.data);
    assert(esp_vision_display_begin_paint() == ESP_OK);
    assert(esp_vision_display_get_frame(&capture) == ESP_ERR_INVALID_STATE);
    pattern(123);
    assert(esp_vision_display_write(&img, NULL) == ESP_OK);
    memcpy(expected, source, sizeof(expected));
    check_frame();
    assert(esp_vision_display_begin_paint() == ESP_OK);
    source[6][8] ^= 0xffff;
    update(regions, 1);
    if (!ESP_VISION_LCD_SINGLE_RGB565_FB) {
        fail_drain = true;
        assert(esp_vision_display_update(&img, regions, 1) == ESP_ERR_TIMEOUT);
        assert(esp_vision_display_begin_paint() == ESP_ERR_TIMEOUT);
        fail_drain = false;
        assert(esp_vision_display_begin_paint() == ESP_OK && !pending);
        assert(esp_vision_display_write(&img, NULL) == ESP_OK);
        check_frame();
    }
    assert(esp_vision_display_init(0, 0, 50) == ESP_OK);
    assert(esp_vision_display_get_frame(&capture) == ESP_OK && capture.data != img.data);
    esp_vision_display_deinit();
    assert(!allocations && !pending);
    assert(esp_vision_display_get_frame(&capture) == ESP_ERR_INVALID_STATE);
    return 0;
}
