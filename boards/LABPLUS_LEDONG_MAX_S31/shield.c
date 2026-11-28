/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0
 */
#include "shield.h"
#include "driver/i2c_master.h"
#include "esp_board_periph.h"

static i2c_master_dev_handle_t s_device;
static bool s_bus_acquired;
static unsigned int s_running;

esp_err_t esp_vision_shield_close(void)
{
    if (s_device) {
        for (int motor = 1; motor <= 2; motor++) {
            if (s_running & (1U << motor)) {
                esp_err_t ret = esp_vision_shield_motor(motor, 0);
                if (ret != ESP_OK) {
                    return ret;
                }
            }
        }
        esp_err_t ret = i2c_master_bus_rm_device(s_device);
        if (ret != ESP_OK) {
            return ret;
        }
        s_device = NULL;
    }
    if (s_bus_acquired) {
        esp_err_t ret = esp_board_periph_unref_handle("i2c_master");
        if (ret != ESP_OK) {
            return ret;
        }
        s_bus_acquired = false;
    }
    return ESP_OK;
}

void esp_vision_shield_deinit(void)
{
    (void)esp_vision_shield_close();
}

esp_err_t esp_vision_shield_init(void)
{
    if (s_bus_acquired) {
        return ESP_ERR_INVALID_STATE;
    }
    i2c_master_bus_handle_t bus = NULL;
    esp_err_t ret = esp_board_periph_ref_handle("i2c_master", (void **)&bus);
    if (ret != ESP_OK) {
        return ret;
    }
    s_bus_acquired = true;
    const i2c_device_config_t config = {
        .dev_addr_length = I2C_ADDR_BIT_LEN_7,
        .device_address = 0x11,
        .scl_speed_hz = 100000,
    };
    ret = i2c_master_probe(bus, 0x11, 100);
    if (ret == ESP_OK) {
        ret = i2c_master_bus_add_device(bus, &config, &s_device);
    }
    if (ret != ESP_OK) {
        esp_vision_shield_deinit();
    }
    return ret;
}

esp_err_t esp_vision_shield_battery(uint16_t *millivolts)
{
    if (!s_device) {
        return ESP_ERR_INVALID_STATE;
    }
    const uint8_t command = 0x03;
    uint8_t bytes[2];
    /* STM8 expects a STOP after the command, then a separate read. */
    esp_err_t ret = i2c_master_transmit(s_device, &command, 1, 100);
    if (ret == ESP_OK) {
        ret = i2c_master_receive(s_device, bytes, sizeof(bytes), 100);
    }
    if (ret == ESP_OK) {
        *millivolts = (uint16_t)bytes[0] | ((uint16_t)bytes[1] << 8);
    }
    return ret;
}

esp_err_t esp_vision_shield_motor(int motor, int speed)
{
    if (!s_device) {
        return ESP_ERR_INVALID_STATE;
    }
    if ((motor != 1 && motor != 2) || speed < -100 || speed > 100) {
        return ESP_ERR_INVALID_ARG;
    }
    uint8_t data[] = {(uint8_t)motor, (uint8_t)speed};
    if (speed) {
        s_running |= 1U << motor;
    }
    esp_err_t ret = i2c_master_transmit(s_device, data, sizeof(data), 100);
    if (ret == ESP_OK && speed == 0) {
        s_running &= ~(1U << motor);
    }
    return ret;
}

esp_err_t esp_vision_shield_power_off(void)
{
    if (!s_device) {
        return ESP_ERR_INVALID_STATE;
    }
    const uint8_t data[] = {0x06, 0x01};
    return i2c_master_transmit(s_device, data, sizeof(data), 100);
}
