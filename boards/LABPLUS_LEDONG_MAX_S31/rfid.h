/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0
 */
#pragma once

#include <stddef.h>
#include <stdint.h>
#include "esp_err.h"

esp_err_t esp_vision_rfid_init(void);
void esp_vision_rfid_deinit(void);
esp_err_t esp_vision_rfid_uid(uint8_t uid[10], size_t *length);
