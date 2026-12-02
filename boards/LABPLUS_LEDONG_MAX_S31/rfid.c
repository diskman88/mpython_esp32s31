/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0
 */
#include <string.h>
#include "rfid.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "driver/rc522_i2c.h"
#include "esp_board_periph.h"
#include "rc522.h"
#include "rc522_picc.h"
#include "picc/rc522_mifare.h"

/* Version 4.0.1 exports this destructor but only declares it internally. */
esp_err_t rc522_driver_destroy(rc522_driver_handle_t driver);

static rc522_driver_handle_t s_driver;
static rc522_handle_t s_scanner;
static bool s_installed;
static bool s_bus_acquired;
static portMUX_TYPE s_lock = portMUX_INITIALIZER_UNLOCKED;
static uint8_t s_uid[RC522_PICC_UID_SIZE_MAX];
static size_t s_uid_length;
static rc522_picc_t s_card;
static SemaphoreHandle_t s_reader_mutex;

static void on_card(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    (void)arg;
    (void)base;
    (void)id;
    rc522_picc_state_changed_event_t *event = data;
    rc522_picc_t *picc = event->picc;
    portENTER_CRITICAL(&s_lock);
    if (picc->state == RC522_PICC_STATE_ACTIVE || picc->state == RC522_PICC_STATE_ACTIVE_H) {
        s_uid_length = picc->uid.length <= sizeof(s_uid) ? picc->uid.length : 0;
        memcpy(s_uid, picc->uid.value, s_uid_length);
        s_card = *picc;
    } else if (picc->state == RC522_PICC_STATE_IDLE) {
        s_uid_length = 0;
    }
    portEXIT_CRITICAL(&s_lock);
}

void esp_vision_rfid_deinit(void)
{
    if (s_scanner) {
        rc522_destroy(s_scanner);
        s_scanner = NULL;
    }
    if (s_reader_mutex) {
        vSemaphoreDelete(s_reader_mutex);
        s_reader_mutex = NULL;
    }
    if (s_installed) {
        rc522_driver_uninstall(s_driver);
        s_installed = false;
    }
    if (s_driver) {
        rc522_driver_destroy(s_driver);
        s_driver = NULL;
    }
    if (s_bus_acquired) {
        esp_board_periph_unref_handle("i2c_master");
        s_bus_acquired = false;
    }
    portENTER_CRITICAL(&s_lock);
    s_uid_length = 0;
    portEXIT_CRITICAL(&s_lock);
}

esp_err_t esp_vision_rfid_init(void)
{
    if (s_driver || s_bus_acquired) {
        return ESP_ERR_INVALID_STATE;
    }
    i2c_master_bus_handle_t bus = NULL;
    esp_err_t ret = esp_board_periph_ref_handle("i2c_master", (void **)&bus);
    if (ret != ESP_OK) {
        return ret;
    }
    s_bus_acquired = true;
    rc522_i2c_config_t config = {
        .bus = bus,
        .dev_config = {
            .dev_addr_length = I2C_ADDR_BIT_LEN_7,
            .device_address = 0x2f,
            .scl_speed_hz = 100000,
        },
        .rst_io_num = -1,
    };
    ret = rc522_i2c_create(&config, &s_driver);
    if (ret != ESP_OK) {
        goto fail;
    }
    ret = rc522_driver_install(s_driver);
    if (ret != ESP_OK) {
        goto fail;
    }
    s_installed = true;
    s_reader_mutex = xSemaphoreCreateMutex();
    if (!s_reader_mutex) {
        ret = ESP_ERR_NO_MEM;
        goto fail;
    }
    rc522_config_t scanner_config = {.driver = s_driver, .task_mutex = s_reader_mutex};
    ret = rc522_create(&scanner_config, &s_scanner);
    if (ret != ESP_OK) {
        goto fail;
    }
    ret = rc522_register_events(s_scanner, RC522_EVENT_PICC_STATE_CHANGED, on_card, NULL);
    if (ret != ESP_OK) {
        goto fail;
    }
    ret = rc522_start(s_scanner);
    if (ret != ESP_OK) {
        goto fail;
    }
    return ESP_OK;
fail:
    esp_vision_rfid_deinit();
    return ret;
}

esp_err_t esp_vision_rfid_uid(uint8_t uid[10], size_t *length)
{
    if (!s_scanner) {
        return ESP_ERR_INVALID_STATE;
    }
    portENTER_CRITICAL(&s_lock);
    *length = s_uid_length;
    memcpy(uid, s_uid, s_uid_length);
    portEXIT_CRITICAL(&s_lock);
    return ESP_OK;
}

static void wallet_encode(uint8_t data[16], uint8_t block, uint32_t value)
{
    for (size_t i = 0; i < 4; ++i) {
        const uint8_t byte = value >> (8 * i);
        data[i] = byte;
        data[i + 4] = (uint8_t)~byte;
        data[i + 8] = byte;
    }
    data[12] = data[14] = block;
    data[13] = data[15] = (uint8_t)~block;
}

static esp_err_t wallet_update(const rc522_picc_t *card, esp_vision_rfid_wallet_op_t op,
                               uint8_t block, uint32_t amount, uint32_t *balance)
{
    uint8_t data[16], expected[16];
    esp_err_t ret = rc522_mifare_read(s_scanner, card, block, data);
    if (ret != ESP_OK) {
        return ret;
    }

    uint32_t value = (uint32_t)data[0] | ((uint32_t)data[1] << 8) |
                     ((uint32_t)data[2] << 16) | ((uint32_t)data[3] << 24);
    wallet_encode(expected, block, value);
    if (op == RFID_WALLET_OPEN) {
        const uint8_t blank[16] = {0};
        if (memcmp(data, blank, sizeof(data)) != 0) {
            return ESP_ERR_INVALID_STATE;
        }
        value = amount;
    } else {
        if (value > INT32_MAX || memcmp(data, expected, sizeof(data)) != 0) {
            return ESP_ERR_INVALID_RESPONSE;
        }
        if (op == RFID_WALLET_BALANCE) {
            *balance = value;
            return ESP_OK;
        }
        if (op == RFID_WALLET_DEBIT) {
            if (amount > value) {
                return ESP_VISION_RFID_WALLET_INSUFFICIENT;
            }
            value -= amount;
        } else {
            if (amount > INT32_MAX - value) {
                return ESP_ERR_INVALID_SIZE;
            }
            value += amount;
        }
    }

    wallet_encode(expected, block, value);
    ret = rc522_mifare_write(s_scanner, card, block, expected);
    if (ret == ESP_OK) {
        ret = rc522_mifare_read(s_scanner, card, block, data);
    }
    if (ret != ESP_OK || memcmp(data, expected, sizeof(data)) != 0) {
        return ESP_VISION_RFID_WALLET_UNCERTAIN;
    }
    *balance = value;
    return ESP_OK;
}

esp_err_t esp_vision_rfid_wallet(esp_vision_rfid_wallet_op_t op, const uint8_t *uid, size_t uid_length,
                                 uint8_t block, const uint8_t key[6], bool key_b, uint32_t amount, uint32_t *balance)
{
    if (!s_scanner || !s_reader_mutex) {
        return ESP_ERR_INVALID_STATE;
    }
    /* Keep the first implementation to Classic 1K data blocks outside sector zero. */
    if (block < 4 || block >= 64 || block % 4 == 3 || amount > INT32_MAX ||
            ((op == RFID_WALLET_RECHARGE || op == RFID_WALLET_DEBIT) && amount == 0)) {
        return ESP_ERR_INVALID_ARG;
    }
    if (xSemaphoreTake(s_reader_mutex, pdMS_TO_TICKS(1000)) != pdTRUE) {
        return ESP_ERR_TIMEOUT;
    }

    portENTER_CRITICAL(&s_lock);
    bool matches = s_uid_length >= 4 && s_uid_length == uid_length && memcmp(s_uid, uid, uid_length) == 0;
    rc522_picc_t card = s_card;
    portEXIT_CRITICAL(&s_lock);

    esp_err_t ret = ESP_ERR_NOT_FOUND;
    if (matches) {
        ret = ESP_ERR_NOT_SUPPORTED;
        if (card.type == RC522_PICC_TYPE_MIFARE_1K || card.type == RC522_PICC_TYPE_MIFARE_4K) {
            rc522_mifare_key_t credential = {.type = key_b ? RC522_MIFARE_KEY_B : RC522_MIFARE_KEY_A};
            memcpy(credential.value, key, sizeof(credential.value));
            ret = rc522_mifare_auth(s_scanner, &card, block, &credential);
            if (ret == ESP_OK) {
                ret = wallet_update(&card, op, block, amount, balance);
            }
            (void)rc522_mifare_deauth(s_scanner, &card);
        }
    }
    xSemaphoreGive(s_reader_mutex);
    return ret;
}
