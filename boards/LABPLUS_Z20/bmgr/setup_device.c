/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 *
 * SPDX-License-Identifier: Apache-2.0
 */

#include "esp_lcd_panel_vendor.h"

// The ST7789 accepts little-endian RGB565 directly, preserving the framebuffer
// for subsequent drawing and screen capture.
esp_err_t lcd_panel_factory_entry_t(esp_lcd_panel_io_handle_t io,
                                    const esp_lcd_panel_dev_config_t *config,
                                    esp_lcd_panel_handle_t *panel)
{
    return esp_lcd_new_panel_st7789(io, config, panel);
}
