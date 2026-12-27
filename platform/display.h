/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 *
 * SPDX-License-Identifier: Apache-2.0
 */

#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "esp_err.h"
#include "esp_lcd_panel_io.h"
#include "esp_lcd_panel_ops.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef struct image image_t;
typedef struct rectangle rectangle_t;

typedef struct {
    int x;
    int y;
    float x_scale;
    float y_scale;
    bool fit;
    const rectangle_t *roi;
} esp_vision_display_draw_config_t;

void esp_vision_display_init0(void);
uint32_t esp_vision_display_get_default_width(void);
uint32_t esp_vision_display_get_default_height(void);
esp_err_t esp_vision_display_init(uint32_t width, uint32_t height, uint32_t backlight);
// Caller retains the aligned, default-size RGB565 canvas until deinit.
esp_err_t esp_vision_display_init_shared(uint16_t *pixels, uint32_t backlight);
esp_err_t esp_vision_display_begin_paint(void);
void esp_vision_display_deinit(void);
bool esp_vision_display_is_ready(void);

// VM-thread snapshot of the application owner. The boot splash is replaceable.
typedef enum {
    ESP_VISION_DISPLAY_OWNER_NONE,
    ESP_VISION_DISPLAY_OWNER_DIRECT,
    ESP_VISION_DISPLAY_OWNER_LVGL,
} esp_vision_display_owner_t;
esp_vision_display_owner_t esp_vision_display_owner(void);
uint32_t esp_vision_display_get_width(void);
uint32_t esp_vision_display_get_height(void);
uint32_t esp_vision_display_get_backlight(void);
esp_err_t esp_vision_display_set_backlight(uint32_t backlight);
esp_err_t esp_vision_display_clear(bool display_off);
esp_err_t esp_vision_display_write(const image_t *img, const esp_vision_display_draw_config_t *config);
// Same-coordinate rectangles from a display-sized RGB565 canvas.
#define ESP_VISION_DISPLAY_MAX_REGIONS 16
esp_err_t esp_vision_display_update(const image_t *img, const rectangle_t *regions, size_t count);
// Borrow the last RGB565 frame submitted to the panel. Call on the VM task;
// the view expires on the next write, update, clear or deinit. No panel readback.
esp_err_t esp_vision_display_get_frame(image_t *frame);

// Exclusive panel lease for a renderer that manages its own draw buffers.
esp_err_t esp_vision_display_acquire_panel(uint32_t backlight,
                                           esp_lcd_panel_io_handle_t *io_handle,
                                           esp_lcd_panel_handle_t *panel_handle);
esp_err_t esp_vision_display_release_panel(void);
// A leased SPI panel can borrow one canvas until release_panel().
esp_err_t esp_vision_display_alloc_canvas(uint16_t **pixels);
esp_err_t esp_vision_display_submit_canvas(void);
// Report each partial RGB draw on the VM task. Publish only the final tile.
void esp_vision_display_panel_drawn(esp_lcd_panel_handle_t panel, esp_err_t result, bool last);

#ifdef __cplusplus
}
#endif
