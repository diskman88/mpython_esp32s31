/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0
 */
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "esp_err.h"

esp_err_t esp_vision_rfid_init(void);
void esp_vision_rfid_deinit(void);
esp_err_t esp_vision_rfid_uid(uint8_t uid[10], size_t *length);

typedef enum {
    RFID_WALLET_OPEN,
    RFID_WALLET_BALANCE,
    RFID_WALLET_RECHARGE,
    RFID_WALLET_DEBIT,
} esp_vision_rfid_wallet_op_t;

#define ESP_VISION_RFID_WALLET_INSUFFICIENT 0x7a01
#define ESP_VISION_RFID_WALLET_UNCERTAIN 0x7a02

esp_err_t esp_vision_rfid_wallet(esp_vision_rfid_wallet_op_t op, const uint8_t *uid, size_t uid_length,
                                 uint8_t block, const uint8_t key[6], bool key_b, uint32_t amount, uint32_t *balance);
