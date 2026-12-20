/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0
 */
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "esp_err.h"
#include "driver/i2c_master.h"

typedef struct esp_vision_rfid_reader esp_vision_rfid_reader_t;

// Called under the VM lock. The caller keeps the bus live until release.
esp_err_t esp_vision_rfid_acquire(i2c_master_bus_handle_t bus, uint8_t address, esp_vision_rfid_reader_t **out);
void esp_vision_rfid_release(esp_vision_rfid_reader_t *reader);
esp_err_t esp_vision_rfid_uid(esp_vision_rfid_reader_t *reader, uint8_t uid[10], size_t *length);

typedef enum {
    RFID_WALLET_OPEN,
    RFID_WALLET_BALANCE,
    RFID_WALLET_RECHARGE,
    RFID_WALLET_DEBIT,
} esp_vision_rfid_wallet_op_t;

#define ESP_VISION_RFID_WALLET_INSUFFICIENT 0x7a01
#define ESP_VISION_RFID_WALLET_UNCERTAIN 0x7a02

esp_err_t esp_vision_rfid_wallet(esp_vision_rfid_reader_t *reader, esp_vision_rfid_wallet_op_t op, const uint8_t *uid, size_t uid_length,
                                 uint8_t block, const uint8_t key[6], bool key_b, uint32_t amount, uint32_t *balance);
