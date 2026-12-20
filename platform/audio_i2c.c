// SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
// SPDX-License-Identifier: Apache-2.0

#include "driver/i2c_master.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

// Only audio_codec_ctrl_i2c.c calls these hooks. Keep the driver's timeout
// and retry transient NACKs/timeouts on synchronous register transactions.
esp_err_t esp_vision_audio_i2c_add(i2c_master_bus_handle_t bus, const i2c_device_config_t *config,
                                   i2c_master_dev_handle_t *out)
{
    i2c_device_config_t device = *config;
    if (!device.scl_wait_us) {
        device.scl_wait_us = 20000;
    }
    return i2c_master_bus_add_device(bus, &device, out);
}

esp_err_t esp_vision_audio_i2c_read(i2c_master_dev_handle_t dev, const uint8_t *tx, size_t tx_len,
                                    uint8_t *rx, size_t rx_len, int timeout_ms)
{
    for (unsigned attempt = 1; ; ++attempt) {
        esp_err_t err = rx ? i2c_master_transmit_receive(dev, tx, tx_len, rx, rx_len, timeout_ms)
                        : i2c_master_transmit(dev, tx, tx_len, timeout_ms);
        if (attempt >= 12 || (err != ESP_ERR_TIMEOUT && err != ESP_ERR_INVALID_RESPONSE)) {
            return err;
        }
        vTaskDelay(1);
    }
}

esp_err_t esp_vision_audio_i2c_write(i2c_master_dev_handle_t dev, const uint8_t *tx, size_t tx_len,
                                     int timeout_ms)
{
    return esp_vision_audio_i2c_read(dev, tx, tx_len, NULL, 0, timeout_ms);
}
