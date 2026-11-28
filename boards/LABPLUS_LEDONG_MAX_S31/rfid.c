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

/* Version 4.0.1 exports this destructor but only declares it internally. */
esp_err_t rc522_driver_destroy(rc522_driver_handle_t driver);

static rc522_driver_handle_t s_driver;
static rc522_handle_t s_scanner;
static bool s_installed;
static bool s_bus_acquired;
static portMUX_TYPE s_lock = portMUX_INITIALIZER_UNLOCKED;
static uint8_t s_uid[RC522_PICC_UID_SIZE_MAX];
static size_t s_uid_length;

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
    rc522_config_t scanner_config = {.driver = s_driver};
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
