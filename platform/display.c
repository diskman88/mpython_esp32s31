/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 *
 * SPDX-License-Identifier: Apache-2.0
 */

#include "display.h"

#include <string.h>

#include "esp_heap_caps.h"
#include "esp_idf_version.h"
#include "esp_lcd_panel_io.h"
#include "esp_lcd_panel_ops.h"

#include "boardconfig.h"
#include "ev_memory.h"

#if ESP_VISION_LCD_SINGLE_RGB565_FB
#include "esp_lcd_panel_rgb.h"
#endif

#if ESP_VISION_LCD_BOOT_LOGO
#include "esp_log.h"
#include "jpeg.h"
#endif

#ifdef ESP_VISION_USE_BOARD_MANAGER
#ifdef CONFIG_ESP_BOARD_DEV_LEDC_CTRL_SUPPORT
#include "driver/ledc.h"
#endif
#include "esp_board_manager.h"
#include "esp_board_manager_defs.h"
#include "esp_board_manager_includes.h"
#include "esp_log.h"
#endif

#ifndef CMSIS_MCU_H
#define CMSIS_MCU_H "cmsis_compiler.h"
#endif

#include "imlib.h"

#ifndef ESP_VISION_LCD_WIDTH
#define ESP_VISION_LCD_WIDTH (0)
#endif

#ifndef ESP_VISION_LCD_HEIGHT
#define ESP_VISION_LCD_HEIGHT (0)
#endif

#ifdef ESP_VISION_USE_BOARD_MANAGER

static bool s_board_display_uses_spi;

#ifdef CONFIG_ESP_BOARD_DEV_LEDC_CTRL_SUPPORT
static const char *TAG = "esp_vision_display";
static bool s_board_backlight_initialized;
#endif
#ifdef CONFIG_ESP_BOARD_DEV_DISPLAY_LCD_SUPPORT
static bool s_board_display_initialized;
#endif

esp_err_t esp_vision_board_display_backlight_init(void)
{
#ifdef CONFIG_ESP_BOARD_DEV_LEDC_CTRL_SUPPORT
    if (s_board_backlight_initialized) {
        return ESP_OK;
    }
    if (!esp_board_manager_check_name(ESP_BOARD_DEVICE_NAME_LCD_BRIGHTNESS)) {
        return ESP_OK;
    }

    esp_err_t ret = esp_board_manager_init_device_by_name(ESP_BOARD_DEVICE_NAME_LCD_BRIGHTNESS);
    if (ret == ESP_OK) {
        s_board_backlight_initialized = true;
    }
    return ret;
#else
    return ESP_OK;
#endif
}

void esp_vision_board_display_set_backlight(uint32_t backlight)
{
#ifdef CONFIG_ESP_BOARD_DEV_LEDC_CTRL_SUPPORT
    periph_ledc_handle_t *ledc = NULL;
    dev_ledc_ctrl_config_t *device_config = NULL;
    periph_ledc_config_t *ledc_config = NULL;

    if (!s_board_backlight_initialized ||
            (esp_board_manager_get_device_handle(ESP_BOARD_DEVICE_NAME_LCD_BRIGHTNESS,
                                                 (void **)&ledc) != ESP_OK) ||
            (ledc == NULL) ||
            (esp_board_manager_get_device_config(ESP_BOARD_DEVICE_NAME_LCD_BRIGHTNESS,
                                                 (void **)&device_config) != ESP_OK) ||
            (device_config == NULL) ||
            (esp_board_manager_get_periph_config(device_config->ledc_name,
                                                 (void **)&ledc_config) != ESP_OK) ||
            (ledc_config == NULL)) {
        return;
    }

    uint32_t max_duty = (1U << (uint32_t)ledc_config->duty_resolution) - 1U;
    uint32_t duty = (backlight * max_duty) / 100U;
    if ((ledc_set_duty(ledc->speed_mode, ledc->channel, duty) != ESP_OK) ||
            (ledc_update_duty(ledc->speed_mode, ledc->channel) != ESP_OK)) {
        ESP_LOGW(TAG, "failed to set LCD backlight");
    }
#else
    (void)backlight;
#endif
}

esp_err_t esp_vision_board_display_init_panel(uint32_t width,
                                              uint32_t height,
                                              esp_lcd_panel_io_handle_t *io_handle,
                                              esp_lcd_panel_handle_t *panel_handle)
{
    if ((io_handle == NULL) || (panel_handle == NULL)) {
        return ESP_ERR_INVALID_ARG;
    }
#ifndef CONFIG_ESP_BOARD_DEV_DISPLAY_LCD_SUPPORT
    (void)width;
    (void)height;
    *io_handle = NULL;
    *panel_handle = NULL;
    return ESP_ERR_NOT_SUPPORTED;
#else
    if ((width != ESP_VISION_LCD_WIDTH) || (height != ESP_VISION_LCD_HEIGHT)) {
        return ESP_ERR_INVALID_ARG;
    }
    if (s_board_display_initialized) {
        return ESP_ERR_INVALID_STATE;
    }

    esp_err_t ret = esp_board_manager_init_device_by_name(ESP_BOARD_DEVICE_NAME_DISPLAY_LCD);
    if (ret != ESP_OK) {
        goto fail;
    }
    s_board_display_initialized = true;

    dev_display_lcd_config_t *config = NULL;
    ret = esp_board_manager_get_device_config(ESP_BOARD_DEVICE_NAME_DISPLAY_LCD,
                                              (void **)&config);
    if ((ret != ESP_OK) || (config == NULL) || (config->sub_type == NULL)) {
        ret = (ret == ESP_OK) ? ESP_ERR_INVALID_STATE : ret;
        goto fail;
    }
    s_board_display_uses_spi = strcmp(config->sub_type, ESP_BOARD_DEVICE_LCD_SUB_TYPE_SPI) == 0;

    dev_display_lcd_handles_t *display = NULL;
    ret = esp_board_manager_get_device_handle(ESP_BOARD_DEVICE_NAME_DISPLAY_LCD,
                                              (void **)&display);
    if ((ret != ESP_OK) || (display == NULL) || (display->panel_handle == NULL)) {
        ret = (ret == ESP_OK) ? ESP_ERR_INVALID_STATE : ret;
        goto fail;
    }

    *io_handle = display->io_handle;
    *panel_handle = display->panel_handle;
    return ESP_OK;

fail:
    if (s_board_display_initialized) {
        if (esp_board_manager_deinit_device_by_name(ESP_BOARD_DEVICE_NAME_DISPLAY_LCD) == ESP_OK) {
            s_board_display_initialized = false;
        }
    }
#ifdef CONFIG_ESP_BOARD_DEV_LEDC_CTRL_SUPPORT
    if (s_board_backlight_initialized) {
        if (esp_board_manager_deinit_device_by_name(ESP_BOARD_DEVICE_NAME_LCD_BRIGHTNESS) == ESP_OK) {
            s_board_backlight_initialized = false;
        }
    }
#endif
    return ret;
#endif
}

static esp_err_t esp_vision_board_display_release_panel(esp_lcd_panel_io_handle_t io_handle,
                                                        esp_lcd_panel_handle_t panel_handle)
{
    (void)io_handle;
    esp_err_t result = ESP_OK;
#ifdef CONFIG_ESP_BOARD_DEV_DISPLAY_LCD_SUPPORT
    if (s_board_display_initialized && panel_handle != NULL) {
        (void)esp_lcd_panel_disp_on_off(panel_handle, false);
    }
#else
    (void)panel_handle;
#endif
#ifdef CONFIG_ESP_BOARD_DEV_LEDC_CTRL_SUPPORT
    if (s_board_backlight_initialized) {
        esp_vision_board_display_set_backlight(0);
        esp_err_t ret = esp_board_manager_deinit_device_by_name(ESP_BOARD_DEVICE_NAME_LCD_BRIGHTNESS);
        if (ret == ESP_OK) {
            s_board_backlight_initialized = false;
        } else {
            result = ret;
        }
    }
#endif
#ifdef CONFIG_ESP_BOARD_DEV_DISPLAY_LCD_SUPPORT
    if (s_board_display_initialized) {
        esp_err_t ret = esp_board_manager_deinit_device_by_name(ESP_BOARD_DEVICE_NAME_DISPLAY_LCD);
        if (ret == ESP_OK) {
            s_board_display_initialized = false;
        } else {
            result = ret;
        }
    }
#endif
    return result;
}

void esp_vision_board_display_deinit_panel(esp_lcd_panel_io_handle_t io_handle,
                                           esp_lcd_panel_handle_t panel_handle)
{
    (void)esp_vision_board_display_release_panel(io_handle, panel_handle);
}

#else

esp_err_t esp_vision_board_display_init_panel(uint32_t width,
                                              uint32_t height,
                                              esp_lcd_panel_io_handle_t *io_handle,
                                              esp_lcd_panel_handle_t *panel_handle);
void esp_vision_board_display_deinit_panel(esp_lcd_panel_io_handle_t io_handle,
                                           esp_lcd_panel_handle_t panel_handle);
esp_err_t esp_vision_board_display_backlight_init(void);
void esp_vision_board_display_set_backlight(uint32_t backlight);

static esp_err_t esp_vision_board_display_release_panel(esp_lcd_panel_io_handle_t io_handle,
                                                        esp_lcd_panel_handle_t panel_handle)
{
    esp_vision_board_display_deinit_panel(io_handle, panel_handle);
    return ESP_OK;
}

#endif

typedef struct {
    bool ready;
    bool frame_valid;
    bool dma_pending;
    bool shared;
    bool painting;
    bool panel_leased;
    bool panel_draw_failed;
    bool boot_splash;
    uint32_t width;
    uint32_t height;
    uint32_t backlight;
    esp_lcd_panel_io_handle_t io_handle;
    esp_lcd_panel_handle_t panel_handle;
    uint16_t *framebuffer;
    uint16_t *strip;
    uint16_t *alternate;
    size_t framebuffer_size;
} esp_vision_display_context_t;

static esp_vision_display_context_t s_display;

static uint32_t esp_vision_display_clamp_backlight(uint32_t backlight)
{
    return (backlight > 100U) ? 100U : backlight;
}

static void esp_vision_display_release_framebuffer(void)
{
    if (s_display.strip != NULL) {
        heap_caps_free(s_display.strip);
        s_display.strip = NULL;
    }
    s_display.dma_pending = false;
    if (s_display.alternate != NULL) {
        heap_caps_free(s_display.alternate);
        s_display.alternate = NULL;
    }
    if (s_display.framebuffer != NULL && !s_display.shared) {
        heap_caps_free(s_display.framebuffer);
    }
    s_display.shared = false;
    s_display.painting = false;
    s_display.framebuffer = NULL;
    s_display.framebuffer_size = 0;
}

static esp_err_t esp_vision_display_alloc_framebuffer(uint32_t width, uint32_t height)
{
    size_t size = width * height * sizeof(uint16_t);

    s_display.framebuffer = esp_vision_memory_aligned_alloc(16,
                                                            size,
                                                            MALLOC_CAP_DMA | MALLOC_CAP_8BIT);
    if (s_display.framebuffer == NULL) {
        // The P4X_EYE SPI panel can stage a non-DMA draw source into bounded
        // DMA transfers. Keep this fallback explicit because it may not meet
        // the direct-DMA capability requirement above.
        s_display.framebuffer = esp_vision_memory_aligned_alloc_caps(16, size, MALLOC_CAP_8BIT);
    }
    if (s_display.framebuffer == NULL) {
        return ESP_ERR_NO_MEM;
    }

    s_display.framebuffer_size = size;
    memset(s_display.framebuffer, 0, s_display.framebuffer_size);
    return ESP_OK;
}

static esp_err_t esp_vision_display_panel_disp_on_off(bool on)
{
    esp_err_t ret = esp_lcd_panel_disp_on_off(s_display.panel_handle, on);
    return (ret == ESP_ERR_NOT_SUPPORTED) ? ESP_OK : ret;
}

static bool esp_vision_display_uses_spi(void)
{
#ifdef ESP_VISION_USE_BOARD_MANAGER
    return s_board_display_uses_spi;
#else
    return s_display.io_handle != NULL;
#endif
}

static esp_err_t esp_vision_display_drain(void)
{
    if (!s_display.dma_pending) {
        return ESP_OK;
    }
    // A failed drain must also be retried before a recovery write reuses the buffer.
    esp_err_t ret = esp_lcd_panel_io_tx_param(s_display.io_handle, -1, NULL, 0);
    s_display.dma_pending = ret != ESP_OK;
    return ret;
}

static esp_err_t esp_vision_display_queue_rect(int x, int y, int w, int h, const uint16_t *pixels)
{
    esp_err_t ret = esp_lcd_panel_draw_bitmap(s_display.panel_handle, x, y, x + w, y + h, pixels);
    // Even a failed SPI submission can leave the source borrowed by DMA.
    s_display.dma_pending = esp_vision_display_uses_spi() && s_display.io_handle != NULL;
    return ret;
}

static esp_err_t esp_vision_display_draw_rect(int x, int y, int w, int h, const uint16_t *pixels)
{
    esp_err_t ret = esp_vision_display_queue_rect(x, y, w, h, pixels);
    esp_err_t drain_ret = esp_vision_display_drain();
    return ret == ESP_OK ? drain_ret : ret;
}

static esp_err_t esp_vision_display_submit_frame(void)
{
    s_display.frame_valid = false;
    esp_err_t ret = esp_vision_display_draw_rect(0, 0, s_display.width, s_display.height, s_display.framebuffer);
    s_display.frame_valid = (ret == ESP_OK);
    s_display.painting = false;
    return ret;
}

void esp_vision_display_init0(void)
{
    esp_vision_display_deinit();
    memset(&s_display, 0, sizeof(s_display));

#if ESP_VISION_LCD_BOOT_LOGO
    // Only hardware startup shows the splash. Soft resets retain lazy LCD allocation.
    static bool first_boot = true;
    if (!first_boot) {
        return;
    }
    first_boot = false;

    extern const uint8_t esp_vision_boot_logo_start[];
    extern const uint8_t esp_vision_boot_logo_end[];
    size_t size = (uintptr_t)esp_vision_boot_logo_end - (uintptr_t)esp_vision_boot_logo_start;
    esp_err_t ret = esp_vision_display_init(0, 0, 0);
    if (ret == ESP_OK) {
        // Reuse the normal LCD framebuffer so capture and the first Display() share it.
        image_t frame;
        ret = esp_vision_display_get_frame(&frame);
        if (ret == ESP_OK) {
            ret = esp_vision_jpeg_decode(esp_vision_boot_logo_start, size, &frame);
        }
        if (ret == ESP_OK) {
            ret = esp_vision_display_submit_frame();
        }
        if (ret == ESP_OK) {
            ret = esp_vision_display_set_backlight(100);
            s_display.boot_splash = ret == ESP_OK;
        }
    }
    if (ret != ESP_OK) {
        esp_vision_display_deinit();
        ESP_LOGW("display", "Boot logo unavailable: %s", esp_err_to_name(ret));
    }
#endif
}

uint32_t esp_vision_display_get_default_width(void)
{
    return ESP_VISION_LCD_WIDTH;
}

uint32_t esp_vision_display_get_default_height(void)
{
    return ESP_VISION_LCD_HEIGHT;
}

static esp_err_t display_init(uint32_t width, uint32_t height, uint32_t backlight, uint16_t *pixels)
{
    if (s_display.panel_leased) {
        return ESP_ERR_INVALID_STATE;
    }
    if (width == 0) {
        width = ESP_VISION_LCD_WIDTH;
    }
    if (height == 0) {
        height = ESP_VISION_LCD_HEIGHT;
    }
    if ((width == 0) || (height == 0)) {
        return ESP_ERR_NOT_SUPPORTED;
    }

    if (s_display.ready) {
        if (!pixels && !s_display.shared && (s_display.width == width) && (s_display.height == height)) {
            s_display.boot_splash = false;
            return esp_vision_display_set_backlight(backlight);
        }
        esp_vision_display_deinit();
    }

    esp_err_t ret;
    if (pixels) {
        s_display.framebuffer = pixels;
        s_display.framebuffer_size = width * height * sizeof(*pixels);
        s_display.shared = true;
    } else {
        ret = esp_vision_display_alloc_framebuffer(width, height);
        if (ret != ESP_OK) {
            return ret;
        }
    }

    ret = esp_vision_board_display_backlight_init();
    if (ret != ESP_OK) {
        esp_vision_display_release_framebuffer();
        return ret;
    }

    ret = esp_vision_board_display_init_panel(width, height, &s_display.io_handle, &s_display.panel_handle);
    if (ret != ESP_OK) {
        esp_vision_display_release_framebuffer();
        return ret;
    }

    s_display.ready = true;
    s_display.width = width;
    s_display.height = height;
    s_display.backlight = esp_vision_display_clamp_backlight(backlight);
    esp_vision_board_display_set_backlight(s_display.backlight);
    ret = esp_vision_display_clear(false);
    if (ret != ESP_OK) {
        esp_vision_display_deinit();
    }
    return ret;
}

esp_err_t esp_vision_display_init(uint32_t width, uint32_t height, uint32_t backlight)
{
    return display_init(width, height, backlight, NULL);
}

esp_err_t esp_vision_display_init_shared(uint16_t *pixels, uint32_t backlight)
{
    if (!pixels || esp_vision_display_owner() != ESP_VISION_DISPLAY_OWNER_NONE) {
        return ESP_ERR_INVALID_STATE;
    }
    return display_init(0, 0, backlight, pixels);
}

esp_err_t esp_vision_display_begin_paint(void)
{
    if (!s_display.ready || !s_display.shared) {
        return ESP_ERR_INVALID_STATE;
    }
    esp_err_t ret = esp_vision_display_drain();
    if (ret == ESP_OK) {
        s_display.painting = true;
    }
    return ret;
}

void esp_vision_display_deinit(void)
{
    if (s_display.panel_leased) {
        return;
    }
    if ((s_display.panel_handle != NULL) || (s_display.io_handle != NULL)) {
        // Retry a failed SPI drain while the IO handle is still live. Panel
        // teardown also waits for outstanding transactions before freeing IO.
        (void)esp_vision_display_drain();
        esp_vision_board_display_deinit_panel(s_display.io_handle, s_display.panel_handle);
        s_display.panel_handle = NULL;
        s_display.io_handle = NULL;
    }
    esp_vision_display_release_framebuffer();
    s_display.ready = false;
    s_display.frame_valid = false;
    s_display.boot_splash = false;
    s_display.width = 0;
    s_display.height = 0;
    s_display.backlight = 0;
}

esp_err_t esp_vision_display_acquire_panel(uint32_t backlight,
                                           esp_lcd_panel_io_handle_t *io_handle,
                                           esp_lcd_panel_handle_t *panel_handle)
{
    if (io_handle == NULL || panel_handle == NULL) {
        return ESP_ERR_INVALID_ARG;
    }
    *io_handle = NULL;
    *panel_handle = NULL;
    // Only the unclaimed boot splash can yield the panel automatically.
    if (s_display.boot_splash) {
        esp_vision_display_deinit();
    }
    if (s_display.panel_leased || s_display.ready) {
        return ESP_ERR_INVALID_STATE;
    }
    if (ESP_VISION_LCD_WIDTH == 0 || ESP_VISION_LCD_HEIGHT == 0) {
        return ESP_ERR_NOT_SUPPORTED;
    }
    esp_err_t ret = esp_vision_board_display_backlight_init();
    if (ret != ESP_OK) {
        return ret;
    }
    ret = esp_vision_board_display_init_panel(ESP_VISION_LCD_WIDTH, ESP_VISION_LCD_HEIGHT,
                                              &s_display.io_handle, &s_display.panel_handle);
    if (ret != ESP_OK) {
        s_display.panel_leased = true;
        esp_err_t release_ret = esp_vision_display_release_panel();
        return release_ret == ESP_OK ? ret : release_ret;
    }
    s_display.panel_leased = true;
    s_display.frame_valid = false;
    s_display.panel_draw_failed = false;
    ret = esp_vision_display_panel_disp_on_off(true);
    if (ret != ESP_OK) {
        esp_err_t release_ret = esp_vision_display_release_panel();
        return release_ret == ESP_OK ? ret : release_ret;
    }
    s_display.width = ESP_VISION_LCD_WIDTH;
    s_display.height = ESP_VISION_LCD_HEIGHT;
    s_display.backlight = esp_vision_display_clamp_backlight(backlight);
    esp_vision_board_display_set_backlight(s_display.backlight);
    *io_handle = s_display.io_handle;
    *panel_handle = s_display.panel_handle;
    return ESP_OK;
}

#if ESP_VISION_LCD_LVGL_SPI
esp_err_t esp_vision_display_alloc_canvas(uint16_t **pixels)
{
    if (!s_display.panel_leased || s_display.framebuffer || !pixels) {
        return ESP_ERR_INVALID_STATE;
    }
    // Keep internal DMA memory available to I2S, Wi-Fi and SPI staging.
    // A failed PSRAM allocation must not consume the internal heap.
    size_t size = s_display.width * s_display.height * sizeof(uint16_t);
    uint16_t *canvas = esp_vision_memory_aligned_alloc_caps(16, size, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (canvas == NULL) {
        return ESP_ERR_NO_MEM;
    }
    memset(canvas, 0, size);
    s_display.framebuffer = canvas;
    s_display.framebuffer_size = size;
    *pixels = canvas;
    return ESP_OK;
}

esp_err_t esp_vision_display_submit_canvas(void)
{
    if (!s_display.panel_leased || !s_display.framebuffer) {
        return ESP_ERR_INVALID_STATE;
    }
    return esp_vision_display_submit_frame();
}
#endif

esp_err_t esp_vision_display_release_panel(void)
{
    if (s_display.panel_leased) {
        s_display.frame_valid = false;
        esp_err_t ret = esp_vision_board_display_release_panel(s_display.io_handle, s_display.panel_handle);
        if (ret != ESP_OK) {
            return ret;
        }
#if ESP_VISION_LCD_LVGL_SPI
        esp_vision_display_release_framebuffer();
#endif
        s_display.panel_leased = false;
        s_display.io_handle = NULL;
        s_display.panel_handle = NULL;
        s_display.width = 0;
        s_display.height = 0;
        s_display.backlight = 0;
    }
    return ESP_OK;
}

esp_vision_display_owner_t esp_vision_display_owner(void)
{
    if (s_display.panel_leased) {
        return ESP_VISION_DISPLAY_OWNER_LVGL;
    }
    return s_display.ready && !s_display.boot_splash ? ESP_VISION_DISPLAY_OWNER_DIRECT : ESP_VISION_DISPLAY_OWNER_NONE;
}

bool esp_vision_display_is_ready(void)
{
    return s_display.ready;
}

void esp_vision_display_panel_drawn(esp_lcd_panel_handle_t panel, esp_err_t result, bool last)
{
    if (s_display.panel_leased && panel == s_display.panel_handle) {
        // A failed tile stops the LVGL port. Later tiles cannot repair the frame.
        s_display.panel_draw_failed |= result != ESP_OK;
        s_display.frame_valid = last && !s_display.panel_draw_failed;
    }
}

esp_err_t esp_vision_display_get_frame(image_t *frame)
{
    if (frame == NULL) {
        return ESP_ERR_INVALID_ARG;
    }
    if ((ESP_VISION_LCD_WIDTH == 0) || (ESP_VISION_LCD_HEIGHT == 0)) {
        return ESP_ERR_NOT_SUPPORTED;
    }
    if (s_display.painting) {
        return ESP_ERR_INVALID_STATE;
    }
    void *pixels = s_display.framebuffer;
    size_t size = s_display.framebuffer_size;
#if ESP_VISION_LCD_SINGLE_RGB565_FB
    if (s_display.panel_leased) {
        if (!s_display.frame_valid) {
            return ESP_ERR_INVALID_STATE;
        }
        // LVGL partial draws and JPEG encoding run serially on the VM. The
        // panel owns this buffer; never store it in the direct display cache.
        esp_err_t ret = esp_lcd_rgb_panel_get_frame_buffer(s_display.panel_handle, 1, &pixels);
        if (ret != ESP_OK) {
            return ret;
        }
        size = s_display.width * s_display.height * sizeof(uint16_t);
    } else
#endif
        if ((!s_display.ready && !s_display.panel_leased) || !s_display.frame_valid) {
            return ESP_ERR_INVALID_STATE;
        }
    if (pixels == NULL) {
        return ESP_ERR_INVALID_STATE;
    }
    *frame = (image_t) {
        .w = (int)s_display.width,
        .h = (int)s_display.height,
        .pixfmt = PIXFORMAT_RGB565,
        .size = size,
        .data = pixels,
    };
    return ESP_OK;
}

uint32_t esp_vision_display_get_width(void)
{
    return s_display.width;
}

uint32_t esp_vision_display_get_height(void)
{
    return s_display.height;
}

uint32_t esp_vision_display_get_backlight(void)
{
    return s_display.backlight;
}

esp_err_t esp_vision_display_set_backlight(uint32_t backlight)
{
    if (!s_display.ready) {
        return ESP_ERR_INVALID_STATE;
    }

    s_display.backlight = esp_vision_display_clamp_backlight(backlight);
    esp_vision_board_display_set_backlight(s_display.backlight);
    return ESP_OK;
}

esp_err_t esp_vision_display_clear(bool display_off)
{
    if (!s_display.ready) {
        return ESP_ERR_INVALID_STATE;
    }

    esp_err_t ret = esp_vision_display_drain();
    if (ret != ESP_OK) {
        return ret;
    }
    if (display_off) {
        return esp_vision_display_panel_disp_on_off(false);
    }

    ret = esp_vision_display_panel_disp_on_off(true);
    if (ret != ESP_OK) {
        return ret;
    }

    memset(s_display.framebuffer, 0, s_display.framebuffer_size);
    return esp_vision_display_submit_frame();
}

static void esp_vision_display_get_fit_transform(const image_t *img,
                                                 const rectangle_t *roi,
                                                 int *x,
                                                 int *y,
                                                 float *x_scale,
                                                 float *y_scale)
{
    float scale_x = (float)s_display.width / (float)roi->w;
    float scale_y = (float)s_display.height / (float)roi->h;
    float scale = (scale_x < scale_y) ? scale_x : scale_y;
    int out_w = (int)((float)roi->w * scale);
    int out_h = (int)((float)roi->h * scale);

    (void)img;

    *x = ((int)s_display.width - out_w) / 2;
    *y = ((int)s_display.height - out_h) / 2;
    *x_scale = scale;
    *y_scale = scale;
}

esp_err_t esp_vision_display_write(const image_t *img, const esp_vision_display_draw_config_t *config)
{
    if (!s_display.ready) {
        return ESP_ERR_INVALID_STATE;
    }
    if (img == NULL || img->data == NULL) {
        return ESP_ERR_INVALID_ARG;
    }
    esp_err_t ret = esp_vision_display_drain();
    if (ret != ESP_OK) {
        return ret;
    }

    rectangle_t full_roi = {
        .x = 0,
        .y = 0,
        .w = img->w,
        .h = img->h,
    };
    const rectangle_t *roi = (config != NULL && config->roi != NULL) ? config->roi : &full_roi;
    int x = (config != NULL) ? config->x : 0;
    int y = (config != NULL) ? config->y : 0;
    float x_scale = (config != NULL) ? config->x_scale : 1.0f;
    float y_scale = (config != NULL) ? config->y_scale : 1.0f;

    if ((config == NULL) || config->fit) {
        esp_vision_display_get_fit_transform(img, roi, &x, &y, &x_scale, &y_scale);
    }

    if (img->pixfmt == PIXFORMAT_RGB565 && img->w == (int)s_display.width && img->h == (int)s_display.height &&
            roi->x == 0 && roi->y == 0 && roi->w == img->w && roi->h == img->h &&
            x == 0 && y == 0 && x_scale == 1.0f && y_scale == 1.0f) {
        // A full opaque canvas needs neither a black background nor resampling.
        if (img->data != (uint8_t *)s_display.framebuffer) {
            memmove(s_display.framebuffer, img->data, s_display.framebuffer_size);
        }
        return esp_vision_display_submit_frame();
    }

    image_t dst_img = {
        .w = (int)s_display.width,
        .h = (int)s_display.height,
        .pixfmt = PIXFORMAT_RGB565,
        .size = s_display.framebuffer_size,
        .data = (uint8_t *)s_display.framebuffer,
    };

    memset(dst_img.data, 0, dst_img.size);
    imlib_draw_image(&dst_img,
                     (image_t *)img,
                     x,
                     y,
                     x_scale,
                     y_scale,
                     (rectangle_t *)roi,
                     -1,
                     255,
                     NULL,
                     NULL,
                     IMAGE_HINT_BLACK_BACKGROUND,
                     NULL,
                     NULL,
                     NULL,
                     NULL);

    return esp_vision_display_submit_frame();
}

// One DMA descriptor on ESP32-S3. Allocate only for non-contiguous transfers.
#define DISPLAY_STRIP_BYTES 4092

static esp_err_t esp_vision_display_update_rect(const image_t *img, const rectangle_t *r)
{
    int width = (int)s_display.width;
    int offset = r->y * width + r->x;
    uint16_t *dst = s_display.framebuffer + offset;
    const uint8_t *src = img->data + offset * sizeof(*dst);
    size_t row_bytes = r->w * sizeof(*dst);
    if (r->w == width || r->h == 1) {
        if (src != (uint8_t *)dst) {
            memmove(dst, src, row_bytes * r->h);
        }
        return esp_vision_display_draw_rect(r->x, r->y, r->w, r->h, dst);
    }

    if (src != (uint8_t *)dst) {
        for (int row = 0; row < r->h; ++row) {
            memmove(dst + row * width, src + row * width * sizeof(*dst), row_bytes);
        }
    }
#if ESP_IDF_VERSION >= ESP_IDF_VERSION_VAL(6, 1, 0)
    if (!esp_vision_display_uses_spi()) {
        // RGB and DSI video panels can copy strided pixels into their own framebuffer.
        esp_err_t ret = esp_lcd_panel_draw_bitmap_2d(s_display.panel_handle,
                                                     r->x, r->y, r->x + r->w, r->y + r->h,
                                                     s_display.framebuffer, s_display.width, s_display.height,
                                                     r->x, r->y, r->x + r->w, r->y + r->h);
        if (ret != ESP_ERR_NOT_SUPPORTED) {
            return ret;
        }
    }
#endif

    // draw_bitmap expects packed rows. Under memory pressure submit one row
    // directly at a time, with no allocation or padding outside the rectangle.
    int rows = DISPLAY_STRIP_BYTES / row_bytes;
    if (rows > 1 && s_display.strip == NULL) {
        s_display.strip = esp_vision_memory_aligned_alloc(16, DISPLAY_STRIP_BYTES, MALLOC_CAP_DMA | MALLOC_CAP_8BIT);
    }
    if (s_display.strip == NULL || rows < 1) {
        rows = 1;
    }
    // Pack the next strip while SPI still owns the previous one. Only one
    // transfer is outstanding, even on drivers without completion callbacks.
    bool pipeline = rows > 1 && r->h > rows && esp_vision_display_uses_spi();
    if (pipeline && !s_display.alternate) {
        s_display.alternate = esp_vision_memory_aligned_alloc(16, DISPLAY_STRIP_BYTES, MALLOC_CAP_DMA | MALLOC_CAP_8BIT);
    }
    pipeline = pipeline && s_display.alternate;
    uint16_t *pack = s_display.strip;
    for (int row = 0; row < r->h; row += rows) {
        int n = r->h - row < rows ? r->h - row : rows;
        const uint16_t *pixels = dst + row * width;
        if (n > 1) {
            for (int i = 0; i < n; ++i) {
                memcpy(pack + i * r->w, pixels + i * width, row_bytes);
            }
            pixels = pack;
        }
        esp_err_t ret = esp_vision_display_drain();
        if (ret != ESP_OK) {
            return ret;
        }
        if (pipeline) {
            ret = esp_vision_display_queue_rect(r->x, r->y + row, r->w, n, pixels);
            pack = pack == s_display.strip ? s_display.alternate : s_display.strip;
            if (ret != ESP_OK) {
                (void)esp_vision_display_drain();
            }
        } else {
            ret = esp_vision_display_draw_rect(r->x, r->y + row, r->w, n, pixels);
        }
        if (ret != ESP_OK) {
            return ret;
        }
    }
    return esp_vision_display_drain();
}

esp_err_t esp_vision_display_update(const image_t *img, const rectangle_t *regions, size_t count)
{
    if (!s_display.ready || !s_display.frame_valid) {
        return ESP_ERR_INVALID_STATE;
    }
    if (img == NULL || img->data == NULL || img->pixfmt != PIXFORMAT_RGB565 ||
            img->w != (int)s_display.width || img->h != (int)s_display.height ||
            regions == NULL || count == 0 || count > ESP_VISION_DISPLAY_MAX_REGIONS) {
        return ESP_ERR_INVALID_ARG;
    }
    for (size_t i = 0; i < count; ++i) {
        const rectangle_t *r = &regions[i];
        if (r->x < 0 || r->y < 0 || r->w <= 0 || r->h <= 0 ||
                r->x + r->w > img->w || r->y + r->h > img->h) {
            return ESP_ERR_INVALID_ARG;
        }
    }

    // A partially failed batch cannot provide a consistent capture. Only a
    // successful full write or clear can establish the next baseline.
    s_display.frame_valid = false;
    for (size_t i = 0; i < count; ++i) {
        esp_err_t ret = esp_vision_display_update_rect(img, &regions[i]);
        if (ret != ESP_OK) {
            return ret;
        }
    }
    s_display.painting = false;
    s_display.frame_valid = true;
    return ESP_OK;
}
