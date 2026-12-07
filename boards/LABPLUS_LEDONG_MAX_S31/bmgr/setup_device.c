/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 *
 * SPDX-License-Identifier: Apache-2.0
 */

#include <stddef.h>

#include "driver/gpio.h"
#include "dev_display_lcd.h"
#include "esp_board_manager.h"
#include "esp_board_manager_defs.h"
#include "esp_lcd_st7102.h"
#include "esp_lcd_panel_interface.h"
#include "esp_lcd_panel_ops.h"
#include "esp_lcd_panel_rgb.h"
#include "esp_lcd_touch_st7123.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "st7102_init_cmds.h"

static esp_err_t lcd_panel_swap_xy(esp_lcd_panel_t *panel, bool swap_axes)
{
    (void)panel;
    return swap_axes ? ESP_ERR_NOT_SUPPORTED : ESP_OK;
}

esp_err_t lcd_touch_factory_entry_t(esp_lcd_panel_io_handle_t io,
                                    const esp_lcd_touch_config_t *touch_config,
                                    esp_lcd_touch_handle_t *touch_handle)
{
    const gpio_num_t reset = touch_config->rst_gpio_num;
    if (reset < 0 || reset >= GPIO_NUM_MAX) {
        return ESP_ERR_INVALID_ARG;
    }
    const gpio_config_t reset_config = {
        .pin_bit_mask = 1ULL << reset,
                             .mode = GPIO_MODE_OUTPUT,
    };
    esp_err_t ret = gpio_config(&reset_config);
    if (ret != ESP_OK) {
        return ret;
    }
    ret = gpio_set_level(reset, touch_config->levels.reset);
    if (ret != ESP_OK) {
        goto fail;
    }
    vTaskDelay(pdMS_TO_TICKS(10));
    ret = gpio_set_level(reset, !touch_config->levels.reset);
    if (ret != ESP_OK) {
        goto fail;
    }

    // ST7123 must finish initialization before reading other registers.
    vTaskDelay(pdMS_TO_TICKS(20));
    uint8_t status = 0;
    bool ready = false;
    for (unsigned attempt = 0; attempt < 50; ++attempt) {
        ret = esp_lcd_panel_io_rx_param(io, 0x0001, &status, 1);
        if (ret == ESP_OK) {
            if ((status & 0xf0) || (status & 0x0f) == 2) {
                ESP_LOGE("ledong_touch", "ST7123 error status: 0x%02x", status);
                ret = ESP_ERR_INVALID_RESPONSE;
                goto fail;
            }
            if ((status & 0x0f) == 0) {
                ready = true;
                break;
            }
        } else if (ret != ESP_ERR_INVALID_RESPONSE) {
            goto fail;
        }
        vTaskDelay(pdMS_TO_TICKS(10));
    }
    if (!ready) {
        ESP_LOGE("ledong_touch", "ST7123 did not become ready (status 0x%02x)", status);
        ret = ESP_ERR_TIMEOUT;
        goto fail;
    }

    // The component uses a ten-element report buffer indexed by this value.
    uint8_t max_touches = 0;
    ret = esp_lcd_panel_io_rx_param(io, 0x0009, &max_touches, 1);
    if (ret != ESP_OK) {
        goto fail;
    }
    if (max_touches == 0 || max_touches > 10) {
        ESP_LOGE("ledong_touch", "Invalid ST7123 touch count: %u", max_touches);
        ret = ESP_ERR_INVALID_RESPONSE;
        goto fail;
    }

    // Keep reset deasserted; the component must not reset the chip again.
    esp_lcd_touch_config_t config = *touch_config;
    config.rst_gpio_num = GPIO_NUM_NC;
    ret = esp_lcd_touch_new_i2c_st7123(io, &config, touch_handle);
    if (ret == ESP_OK) {
        return ESP_OK;
    }
fail:
    gpio_reset_pin(reset);
    return ret;
}

esp_err_t lcd_panel_factory_entry_t(esp_lcd_panel_io_handle_t io,
                                    const esp_lcd_panel_dev_config_t *panel_config,
                                    esp_lcd_panel_handle_t *panel_handle)
{
    void *device_config = NULL;
    esp_err_t ret = esp_board_manager_get_device_config(ESP_BOARD_DEVICE_NAME_DISPLAY_LCD,
                                                        &device_config);
    if (ret != ESP_OK) {
        return ret;
    }

    const dev_display_lcd_config_t *lcd_config = device_config;
#ifndef ESP_VISION_LEDONG_PARLIO_VSYNC
    ESP_LOGE("ledong_lcd", "The 480x854 panel requires the ESP-IDF PARLIO VSYNC patch");
    return ESP_ERR_NOT_SUPPORTED;
#endif
    const gpio_num_t reset = panel_config->reset_gpio_num;
    if (reset < 0 || reset >= GPIO_NUM_MAX) {
        return ESP_ERR_INVALID_ARG;
    }
    const gpio_config_t reset_config = {
        .pin_bit_mask = 1ULL << reset,
                             .mode = GPIO_MODE_OUTPUT,
    };
    ret = gpio_config(&reset_config);
    if (ret != ESP_OK) {
        return ret;
    }
    ret = gpio_set_level(reset, 1);
    if (ret == ESP_OK) {
        vTaskDelay(pdMS_TO_TICKS(100));
        ret = gpio_set_level(reset, 0);
    }
    if (ret == ESP_OK) {
        vTaskDelay(pdMS_TO_TICKS(100));
        ret = gpio_set_level(reset, 1);
    }
    if (ret == ESP_OK) {
        vTaskDelay(pdMS_TO_TICKS(600));
    }
    esp_err_t release_ret = gpio_reset_pin(reset);
    if (ret != ESP_OK || release_ret != ESP_OK) {
        return ret != ESP_OK ? ret : release_ret;
    }

    esp_lcd_rgb_panel_config_t rgb_config = lcd_config->sub_cfg.rgb_3wire_spi.rgb_panel_config;
    const gpio_num_t timing_gpios[] = {
        rgb_config.pclk_gpio_num, rgb_config.de_gpio_num,
        rgb_config.hsync_gpio_num, rgb_config.vsync_gpio_num,
    };
#ifdef ESP_VISION_LEDONG_PARLIO_VSYNC
    const esp_lcd_rgb_parlio_vsync_config_t parlio_vsync = {
        .gpio_num = rgb_config.vsync_gpio_num,
        .delay_lines = 0,
    };
    rgb_config.vsync_gpio_num = -1;
    rgb_config.parlio_vsync = &parlio_vsync;
#endif

    st7102_vendor_config_t vendor_config = {
        .init_cmds = ledong_st7102_init_cmds,
        .init_cmds_size = sizeof(ledong_st7102_init_cmds) / sizeof(ledong_st7102_init_cmds[0]),
        .rgb_config = &rgb_config,
        .flags.use_rgb_interface = 1,
    };
    esp_lcd_panel_dev_config_t config = *panel_config;
    config.vendor_config = &vendor_config;
    // The external pull-up holds reset inactive after the board-specific pulse.
    config.reset_gpio_num = -1;

    ret = esp_lcd_new_panel_st7102(io, &config, panel_handle);
    if (ret != ESP_OK) {
        return ret;
    }
    // Board Manager requests swap_xy even when it is disabled.
    (*panel_handle)->swap_xy = lcd_panel_swap_xy;
    const size_t timing_gpio_count = sizeof(timing_gpios) / sizeof(timing_gpios[0]);
    for (size_t i = 0; i < timing_gpio_count + rgb_config.data_width; i++) {
        const gpio_num_t gpio = i < timing_gpio_count
                                ? timing_gpios[i] : rgb_config.data_gpio_nums[i - timing_gpio_count];
        if (gpio < 0) {
            continue;
        }
        ret = gpio_set_drive_capability(gpio, GPIO_DRIVE_CAP_1);
        if (ret != ESP_OK) {
            esp_lcd_panel_del(*panel_handle);
            *panel_handle = NULL;
            return ret;
        }
    }
    return ESP_OK;
}
