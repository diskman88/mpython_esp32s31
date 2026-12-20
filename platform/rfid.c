/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0
 */
#include <stdlib.h>
#include <string.h>
#include "rfid.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "driver/rc522_i2c.h"
#include "rc522.h"
#include "rc522_picc.h"
#include "picc/rc522_mifare.h"

/* Version 4.0.1 exports this destructor but only declares it internally. */
esp_err_t rc522_driver_destroy(rc522_driver_handle_t driver);

struct esp_vision_rfid_reader {
    esp_vision_rfid_reader_t *next;
    i2c_master_bus_handle_t bus;
    uint8_t address;
    size_t refs;
    rc522_driver_handle_t driver;
    rc522_handle_t scanner;
    bool installed;
    portMUX_TYPE lock;
    uint8_t uid[RC522_PICC_UID_SIZE_MAX];
    size_t uid_length;
    rc522_picc_t card;
    SemaphoreHandle_t mutex;
};

// Only the VM modifies the list. Each scanner task sees only its own context.
static esp_vision_rfid_reader_t *readers;

static void on_card(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    esp_vision_rfid_reader_t *reader = arg;
    (void)base;
    (void)id;
    rc522_picc_state_changed_event_t *event = data;
    rc522_picc_t *picc = event->picc;
    portENTER_CRITICAL(&reader->lock);
    if (picc->state == RC522_PICC_STATE_ACTIVE || picc->state == RC522_PICC_STATE_ACTIVE_H) {
        reader->uid_length = picc->uid.length <= sizeof(reader->uid) ? picc->uid.length : 0;
        memcpy(reader->uid, picc->uid.value, reader->uid_length);
        reader->card = *picc;
    } else if (picc->state == RC522_PICC_STATE_IDLE) {
        reader->uid_length = 0;
    }
    portEXIT_CRITICAL(&reader->lock);
}

static void destroy_reader(esp_vision_rfid_reader_t *reader)
{
    if (reader->scanner) {
        rc522_destroy(reader->scanner);
        reader->scanner = NULL;
    }
    if (reader->mutex) {
        vSemaphoreDelete(reader->mutex);
        reader->mutex = NULL;
    }
    if (reader->installed) {
        rc522_driver_uninstall(reader->driver);
        reader->installed = false;
    }
    if (reader->driver) {
        rc522_driver_destroy(reader->driver);
        reader->driver = NULL;
    }
    free(reader);
}

void esp_vision_rfid_release(esp_vision_rfid_reader_t *reader)
{
    if (!reader || --reader->refs) {
        return;
    }
    esp_vision_rfid_reader_t **link = &readers;
    while (*link != reader) {
        link = &(*link)->next;
    }
    *link = reader->next;
    destroy_reader(reader);
}

esp_err_t esp_vision_rfid_acquire(i2c_master_bus_handle_t bus, uint8_t address, esp_vision_rfid_reader_t **out)
{
    if (!bus || !out || address < 0x08 || address > 0x77) {
        return ESP_ERR_INVALID_ARG;
    }
    for (esp_vision_rfid_reader_t *r = readers; r; r = r->next) {
        if (r->bus == bus && r->address == address) {
            ++r->refs;
            *out = r;
            return ESP_OK;
        }
    }
    esp_vision_rfid_reader_t *reader = calloc(1, sizeof(*reader));
    if (!reader) {
        return ESP_ERR_NO_MEM;
    }
    reader->bus = bus;
    reader->address = address;
    reader->refs = 1;
    reader->lock = (portMUX_TYPE)portMUX_INITIALIZER_UNLOCKED;
    rc522_i2c_config_t config = {
        .bus = bus,
        .dev_config = {
            .dev_addr_length = I2C_ADDR_BIT_LEN_7,
            .device_address = address,
            .scl_speed_hz = 100000,
        },
        .rst_io_num = -1,
    };
    esp_err_t ret = rc522_i2c_create(&config, &reader->driver);
    if (ret != ESP_OK) {
        goto fail;
    }
    ret = rc522_driver_install(reader->driver);
    if (ret != ESP_OK) {
        goto fail;
    }
    reader->installed = true;
    reader->mutex = xSemaphoreCreateMutex();
    if (!reader->mutex) {
        ret = ESP_ERR_NO_MEM;
        goto fail;
    }
    rc522_config_t scanner_config = {.driver = reader->driver, .task_mutex = reader->mutex};
    ret = rc522_create(&scanner_config, &reader->scanner);
    if (ret != ESP_OK) {
        goto fail;
    }
    ret = rc522_register_events(reader->scanner, RC522_EVENT_PICC_STATE_CHANGED, on_card, reader);
    if (ret != ESP_OK) {
        goto fail;
    }
    ret = rc522_start(reader->scanner);
    if (ret != ESP_OK) {
        goto fail;
    }
    reader->next = readers;
    readers = reader;
    *out = reader;
    return ESP_OK;
fail:
    destroy_reader(reader);
    return ret;
}

esp_err_t esp_vision_rfid_uid(esp_vision_rfid_reader_t *reader, uint8_t uid[10], size_t *length)
{
    if (!reader || !reader->scanner) {
        return ESP_ERR_INVALID_STATE;
    }
    portENTER_CRITICAL(&reader->lock);
    *length = reader->uid_length;
    memcpy(uid, reader->uid, reader->uid_length);
    portEXIT_CRITICAL(&reader->lock);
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

static esp_err_t wallet_update(esp_vision_rfid_reader_t *reader, const rc522_picc_t *card, esp_vision_rfid_wallet_op_t op,
                               uint8_t block, uint32_t amount, uint32_t *balance)
{
    uint8_t data[16], expected[16];
    esp_err_t ret = rc522_mifare_read(reader->scanner, card, block, data);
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
    ret = rc522_mifare_write(reader->scanner, card, block, expected);
    if (ret == ESP_OK) {
        ret = rc522_mifare_read(reader->scanner, card, block, data);
    }
    if (ret != ESP_OK || memcmp(data, expected, sizeof(data)) != 0) {
        return ESP_VISION_RFID_WALLET_UNCERTAIN;
    }
    *balance = value;
    return ESP_OK;
}

esp_err_t esp_vision_rfid_wallet(esp_vision_rfid_reader_t *reader, esp_vision_rfid_wallet_op_t op, const uint8_t *uid, size_t uid_length,
                                 uint8_t block, const uint8_t key[6], bool key_b, uint32_t amount, uint32_t *balance)
{
    if (!reader || !reader->scanner || !reader->mutex) {
        return ESP_ERR_INVALID_STATE;
    }
    /* Keep the first implementation to Classic 1K data blocks outside sector zero. */
    if (block < 4 || block >= 64 || block % 4 == 3 || amount > INT32_MAX ||
            ((op == RFID_WALLET_RECHARGE || op == RFID_WALLET_DEBIT) && amount == 0)) {
        return ESP_ERR_INVALID_ARG;
    }
    if (xSemaphoreTake(reader->mutex, pdMS_TO_TICKS(1000)) != pdTRUE) {
        return ESP_ERR_TIMEOUT;
    }

    portENTER_CRITICAL(&reader->lock);
    bool matches = reader->uid_length >= 4 && reader->uid_length == uid_length && memcmp(reader->uid, uid, uid_length) == 0;
    rc522_picc_t card = reader->card;
    portEXIT_CRITICAL(&reader->lock);

    esp_err_t ret = ESP_ERR_NOT_FOUND;
    if (matches) {
        ret = ESP_ERR_NOT_SUPPORTED;
        if (card.type == RC522_PICC_TYPE_MIFARE_1K || card.type == RC522_PICC_TYPE_MIFARE_4K) {
            rc522_mifare_key_t credential = {.type = key_b ? RC522_MIFARE_KEY_B : RC522_MIFARE_KEY_A};
            memcpy(credential.value, key, sizeof(credential.value));
            ret = rc522_mifare_auth(reader->scanner, &card, block, &credential);
            if (ret == ESP_OK) {
                ret = wallet_update(reader, &card, op, block, amount, balance);
            }
            (void)rc522_mifare_deauth(reader->scanner, &card);
        }
    }
    xSemaphoreGive(reader->mutex);
    return ret;
}
