/*
 * SPDX-FileCopyrightText: 2026 Labplus
 * SPDX-License-Identifier: Apache-2.0
 */

#include <stdlib.h>
#include <sys/param.h>
#include "esp_check.h"
#include "esp_heap_caps.h"
#include "jd9853.h"
#include "esp_lcd_panel_io.h"
#include "esp_lcd_panel_commands.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

// Fixed 320x172 JD9853 module. The visible area starts at row 34 in landscape.
#define STRIPE_PIXELS (320 * 6)
typedef struct {
    esp_lcd_panel_t base;
    esp_lcd_panel_io_handle_t io;
    uint8_t madctl;
    uint16_t stripe[STRIPE_PIXELS];
} v3_panel_t;

static esp_err_t command(esp_lcd_panel_t *p, int cmd, const void *data, size_t len)
{
    return esp_lcd_panel_io_tx_param(((v3_panel_t *)p)->io, cmd, data, len);
}

static esp_err_t panel_reset(esp_lcd_panel_t *p)
{
    ESP_RETURN_ON_ERROR(command(p, LCD_CMD_SWRESET, NULL, 0), "jd9853", "reset");
    vTaskDelay(pdMS_TO_TICKS(150));
    return ESP_OK;
}

static esp_err_t panel_init(esp_lcd_panel_t *p)
{
    ESP_RETURN_ON_ERROR(command(p, LCD_CMD_SLPOUT, NULL, 0), "jd9853", "sleep out");
    vTaskDelay(pdMS_TO_TICKS(120));
    return command(p, LCD_CMD_COLMOD, (uint8_t[]) {
        0x55
    }, 1);
}

static esp_err_t mirror(esp_lcd_panel_t *p, bool x, bool y)
{
    v3_panel_t *lcd = (v3_panel_t *)p;
    lcd->madctl = (lcd->madctl & 0x3f) | (x ? 0x40 : 0) | (y ? 0x80 : 0);
    return command(p, LCD_CMD_MADCTL, &lcd->madctl, 1);
}

static esp_err_t swap_xy(esp_lcd_panel_t *p, bool swap)
{
    v3_panel_t *lcd = (v3_panel_t *)p;
    lcd->madctl = (lcd->madctl & ~0x20) | (swap ? 0x20 : 0);
    return command(p, LCD_CMD_MADCTL, &lcd->madctl, 1);
}

static esp_err_t power(esp_lcd_panel_t *p, bool on)
{
    return command(p, on ? LCD_CMD_DISPON : LCD_CMD_DISPOFF, NULL, 0);
}

static esp_err_t draw(esp_lcd_panel_t *p, int x, int y, int x1, int y1, const void *data)
{
    if (!data || x < 0 || x >= x1 || x1 > 320 || y < 0 || y >= y1 || y1 > 172) {
        return ESP_ERR_INVALID_ARG;
    }
    v3_panel_t *lcd = (v3_panel_t *)p;
    const uint16_t *src = data;
    const int width = x1 - x;
    uint8_t cols[] = {x >> 8, x, (x1 - 1) >> 8, x1 - 1};
    ESP_RETURN_ON_ERROR(command(p, LCD_CMD_CASET, cols, sizeof(cols)), "jd9853", "columns");
    while (y < y1) {
        int rows = MIN(y1 - y, STRIPE_PIXELS / width);
        uint8_t range[] = {0, y + 34, 0, y + rows + 33};
        ESP_RETURN_ON_ERROR(command(p, LCD_CMD_RASET, range, sizeof(range)), "jd9853", "rows");
        // Transfer big-endian pixels without changing the image or LVGL buffer.
        int pixels = rows * width;
        for (int i = 0; i < pixels; ++i) {
            lcd->stripe[i] = __builtin_bswap16(*src++);
        }
        ESP_RETURN_ON_ERROR(esp_lcd_panel_io_tx_color(lcd->io, LCD_CMD_RAMWR, lcd->stripe, pixels * 2),
                            "jd9853", "pixels");
        ESP_RETURN_ON_ERROR(command(p, -1, NULL, 0), "jd9853", "drain DMA");
        y += rows;
    }
    return ESP_OK;
}

static esp_err_t destroy(esp_lcd_panel_t *p)
{
    free(p);
    return ESP_OK;
}

esp_err_t esp_vision_jd9853_new(esp_lcd_panel_io_handle_t io,
                                const esp_lcd_panel_dev_config_t *config,
                                esp_lcd_panel_handle_t *panel,
                                esp_err_t (*reset)(esp_lcd_panel_t *))
{
    if (!io || !panel || !config || config->bits_per_pixel != 16) {
        return ESP_ERR_INVALID_ARG;
    }
    v3_panel_t *lcd = heap_caps_calloc(1, sizeof(*lcd), MALLOC_CAP_DMA | MALLOC_CAP_INTERNAL);
    if (!lcd) {
        return ESP_ERR_NO_MEM;
    }
    lcd->io = io;
    lcd->madctl = (config->rgb_ele_order == LCD_RGB_ELEMENT_ORDER_BGR) ? 8 : 0;
    lcd->base = (esp_lcd_panel_t) {
        .reset = reset ? reset : panel_reset, .init = panel_init, .del = destroy,
        .draw_bitmap = draw, .mirror = mirror, .swap_xy = swap_xy, .disp_on_off = power,
    };
    *panel = &lcd->base;
    return ESP_OK;
}
