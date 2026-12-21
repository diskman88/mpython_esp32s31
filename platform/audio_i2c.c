// SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
// SPDX-License-Identifier: Apache-2.0

#include "driver/i2c_master.h"
#include "esp_timer.h"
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
    // ES8389/ES8390 can NACK the first DAC read or isolation write after
    // digital reset. Back off without holding the shared bus.
    bool recovering = false;
#ifdef CONFIG_CODEC_ES8389_SUPPORT
    recovering = (rx && tx_len == 1 && tx[0] == 0x40) ||
                 (!rx && tx_len == 2 && tx[0] == 0xf3 && tx[1] == 0x38);
#endif
    int64_t deadline = recovering ? esp_timer_get_time() + 600000 : 0;
    for (unsigned attempt = 1; ; ++attempt) {
        esp_err_t err = rx ? i2c_master_transmit_receive(dev, tx, tx_len, rx, rx_len, timeout_ms)
                        : i2c_master_transmit(dev, tx, tx_len, timeout_ms);
        if ((err != ESP_ERR_TIMEOUT && err != ESP_ERR_INVALID_RESPONSE) ||
                (recovering ? esp_timer_get_time() >= deadline : attempt >= 12)) {
            return err;
        }
        vTaskDelay(recovering ? pdMS_TO_TICKS(25) + 1 : 1);
    }
}

esp_err_t esp_vision_audio_i2c_write(i2c_master_dev_handle_t dev, const uint8_t *tx, size_t tx_len,
                                     int timeout_ms)
{
    return esp_vision_audio_i2c_read(dev, tx, tx_len, NULL, 0, timeout_ms);
}
