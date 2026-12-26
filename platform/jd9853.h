/*
 * SPDX-FileCopyrightText: 2026 Labplus
 * SPDX-License-Identifier: Apache-2.0
 */

#pragma once
#include "esp_lcd_panel_interface.h"
#include "esp_lcd_panel_vendor.h"

esp_err_t esp_vision_jd9853_new(esp_lcd_panel_io_handle_t io,
                                const esp_lcd_panel_dev_config_t *config,
                                esp_lcd_panel_handle_t *panel,
                                esp_err_t (*reset)(esp_lcd_panel_t *));
