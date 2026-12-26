/*
 * SPDX-FileCopyrightText: 2026 Labplus
 * SPDX-License-Identifier: Apache-2.0
 */

#include "jd9853.h"
#include "driver/i2c_master.h"
#include "esp_board_periph.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static esp_err_t ledong_panel_reset(esp_lcd_panel_t *panel)
{
    (void)panel;
    i2c_master_bus_handle_t bus = NULL;
    esp_err_t err = esp_board_periph_ref_handle("i2c_master", (void **)&bus);
    if (err != ESP_OK) {
        return err;
    }
    const i2c_device_config_t dev = {
        .dev_addr_length = I2C_ADDR_BIT_LEN_7, .device_address = 0x11, .scl_speed_hz = 100000,
    };
    i2c_master_dev_handle_t stm8 = NULL;
    err = i2c_master_bus_add_device(bus, &dev, &stm8);
    if (err == ESP_OK) {
        // STOP commits the command. STM8 pulses PD5 low for 10 ms then high for 10 ms.
        const uint8_t command = 0x04;
        err = i2c_master_transmit(stm8, &command, 1, 100);
        if (err == ESP_OK) {
            vTaskDelay(pdMS_TO_TICKS(150));
        }
        esp_err_t removed = i2c_master_bus_rm_device(stm8);
        if (err == ESP_OK) {
            err = removed;
        }
    }
    esp_err_t released = esp_board_periph_unref_handle("i2c_master");
    return err == ESP_OK ? released : err;
}

esp_err_t lcd_panel_factory_entry_t(esp_lcd_panel_io_handle_t io,
                                    const esp_lcd_panel_dev_config_t *config,
                                    esp_lcd_panel_handle_t *panel)
{
    return esp_vision_jd9853_new(io, config, panel, ledong_panel_reset);
}
