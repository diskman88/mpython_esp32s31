/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0
 */
#pragma once
#include <stdint.h>
#include "esp_err.h"

esp_err_t esp_vision_shield_init(void);
void esp_vision_shield_deinit(void);
esp_err_t esp_vision_shield_close(void);
esp_err_t esp_vision_shield_battery(uint16_t *millivolts);
esp_err_t esp_vision_shield_motor(int motor, int speed);
esp_err_t esp_vision_shield_power_off(void);
