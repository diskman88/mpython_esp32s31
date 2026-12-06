/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0
 */
#pragma once
#include "esp_err.h"
#include <stdbool.h>
#include <stdint.h>

esp_err_t esp_vision_imu_init(uint8_t address);
esp_err_t esp_vision_imu_read(float values[7]);
esp_err_t esp_vision_imu_deinit(void);
esp_err_t esp_vision_imu_configure(bool gyro, bool range, uint8_t value);
esp_err_t esp_vision_barometer_init(uint8_t address);
esp_err_t esp_vision_barometer_read(float *temperature, float *pressure);
esp_err_t esp_vision_barometer_deinit(void);
void esp_vision_environment_deinit(void);
esp_err_t esp_vision_magnetometer_init(void);
esp_err_t esp_vision_magnetometer_read(float values[3]);
esp_err_t esp_vision_magnetometer_deinit(void);
esp_err_t esp_vision_light_init(uint8_t gain);
esp_err_t esp_vision_light_read(float *lux, uint32_t *raw);
esp_err_t esp_vision_light_deinit(void);
