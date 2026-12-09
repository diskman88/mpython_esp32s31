/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 *
 * SPDX-License-Identifier: Apache-2.0
 */
#include "audio.h"

#include <limits.h>
#include "dev_audio_codec.h"
#include "driver/i2c_master.h"
#include "driver/i2s_std.h"
#include "esp_board_manager.h"
#include "esp_board_periph.h"
#include "esp_codec_dev.h"
#include "esp_codec_dev_defaults.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#define AUDIO_I2C_ATTEMPTS 12
static const char *TAG = "ledong_audio";

/* Keep the Board Manager's shared hardware I2C bus; retry only codec transfers. */
typedef struct {
    audio_codec_ctrl_if_t base;
    i2c_master_dev_handle_t device;
    uint8_t port;
    uint8_t address;
} audio_retry_ctrl_t;
static audio_retry_ctrl_t s_ctrl;
static const audio_codec_data_if_t *s_data;
static const audio_codec_gpio_if_t *s_gpio;
static const audio_codec_if_t *s_codec;
static esp_codec_dev_handle_t s_device;
static const char *s_i2c_name;
static const char *s_i2s_name;
static bool s_open;
static bool s_record;
static bool s_duplex;
static i2s_chan_handle_t s_rx_channel;

bool esp_vision_audio_is_open(void)
{
    return s_device || s_i2c_name || s_i2s_name;
}

static bool audio_ctrl_is_open(const audio_codec_ctrl_if_t *ctrl)
{
    const audio_retry_ctrl_t *wrapper = (const audio_retry_ctrl_t *)ctrl;
    return wrapper->device != NULL;
}

static int audio_ctrl_info(const audio_codec_ctrl_if_t *ctrl, audio_codec_ctrl_info_t *info)
{
    const audio_retry_ctrl_t *wrapper = (const audio_retry_ctrl_t *)ctrl;
    if (!info) {
        return ESP_CODEC_DEV_INVALID_ARG;
    }
    info->type = AUDIO_CODEC_CTRL_I2C;
    info->i2c.port = wrapper->port;
    info->i2c.addr = wrapper->address;
    return ESP_CODEC_DEV_OK;
}

static int audio_ctrl_transfer(const audio_codec_ctrl_if_t *ctrl, int reg, int reg_len,
                               void *data, int data_len, bool write)
{
    const audio_retry_ctrl_t *wrapper = (const audio_retry_ctrl_t *)ctrl;
    if (!wrapper->device || reg_len != 1 || data_len != 1 || !data) {
        return ESP_CODEC_DEV_INVALID_ARG;
    }
    uint8_t bytes[2] = {(uint8_t)reg, write ? *(uint8_t *)data : 0};
    esp_err_t ret = ESP_FAIL;
    for (int attempt = 0; attempt < AUDIO_I2C_ATTEMPTS; attempt++) {
        ret = write ? i2c_master_transmit(wrapper->device, bytes, sizeof(bytes), 100) :
              i2c_master_transmit_receive(wrapper->device, bytes, 1, data, 1, 100);
        if (ret == ESP_OK) {
            if (attempt) {
                ESP_LOGW(TAG, "codec register 0x%02x recovered after %d retries", reg, attempt);
            }
            return ESP_CODEC_DEV_OK;
        }
        if (ret != ESP_ERR_TIMEOUT && ret != ESP_ERR_INVALID_RESPONSE) {
            break;
        }
        vTaskDelay(pdMS_TO_TICKS(1));
    }
    ESP_LOGE(TAG, "codec register 0x%02x transfer failed: %s", reg, esp_err_to_name(ret));
    return write ? ESP_CODEC_DEV_WRITE_FAIL : ESP_CODEC_DEV_READ_FAIL;
}

static int audio_ctrl_read(const audio_codec_ctrl_if_t *ctrl, int reg, int reg_len,
                           void *data, int data_len)
{
    return audio_ctrl_transfer(ctrl, reg, reg_len, data, data_len, false);
}

static int audio_ctrl_write(const audio_codec_ctrl_if_t *ctrl, int reg, int reg_len,
                            void *data, int data_len)
{
    return audio_ctrl_transfer(ctrl, reg, reg_len, data, data_len, true);
}

void esp_vision_audio_deinit(void)
{
    if (s_open && s_device) {
        (void)esp_codec_dev_close(s_device);
    }
    s_open = false;
    s_duplex = false;
    s_rx_channel = NULL;
    if (s_device) {
        esp_codec_dev_delete(s_device);
        s_device = NULL;
    }
    if (s_codec) {
        audio_codec_delete_codec_if(s_codec);
        s_codec = NULL;
    }
    if (s_ctrl.device) {
        i2c_master_bus_rm_device(s_ctrl.device);
        s_ctrl.device = NULL;
    }
    if (s_gpio) {
        audio_codec_delete_gpio_if(s_gpio);
        s_gpio = NULL;
    }
    if (s_data) {
        audio_codec_delete_data_if(s_data);
        s_data = NULL;
    }
    if (s_i2s_name) {
        (void)esp_board_periph_unref_handle(s_i2s_name);
        s_i2s_name = NULL;
    }
    if (s_i2c_name) {
        (void)esp_board_periph_unref_handle(s_i2c_name);
        s_i2c_name = NULL;
    }
}

static esp_err_t audio_init(bool record, bool duplex)
{
    if (s_device || s_i2c_name || s_i2s_name) {
        return ESP_ERR_INVALID_STATE;
    }
    const char *name = record ? "audio_adc" : "audio_dac";
    dev_audio_codec_config_t *cfg = NULL;
    esp_err_t ret = esp_board_manager_get_device_config(name, (void **)&cfg);
    if (ret != ESP_OK || !cfg || !cfg->i2c_cfg.name || !cfg->i2s_cfg.name) {
        return ret == ESP_OK ? ESP_ERR_INVALID_STATE : ret;
    }

    audio_codec_i2s_cfg_t i2s = {.port = cfg->i2s_cfg.port, .clk_src = cfg->i2s_cfg.clk_src};
    void *channel = NULL;
    ret = esp_board_periph_ref_handle(cfg->i2s_cfg.name, &channel);
    if (ret != ESP_OK) {
        return ret;
    }
    s_i2s_name = cfg->i2s_cfg.name;
    if (record) {
        i2s.rx_handle = channel;
        s_rx_channel = channel;
        i2s_chan_info_t info = {0};
        ret = i2s_channel_get_info(channel, &info);
        if (ret != ESP_OK) {
            goto fail;
        }
        i2s.tx_handle = info.pair_chan;
    } else {
        i2s.tx_handle = channel;
    }
    s_data = audio_codec_new_i2s_data(&i2s);
    s_gpio = audio_codec_new_gpio();
    if (!s_data || !s_gpio) {
        ret = ESP_ERR_NO_MEM;
        goto fail;
    }
    i2c_master_bus_handle_t bus = NULL;
    ret = esp_board_periph_ref_handle(cfg->i2c_cfg.name, (void **)&bus);
    if (ret != ESP_OK) {
        goto fail;
    }
    s_i2c_name = cfg->i2c_cfg.name;
    i2c_device_config_t i2c = {
        .dev_addr_length = I2C_ADDR_BIT_LEN_7,
        .device_address = cfg->i2c_cfg.address >> 1,
                                               .scl_speed_hz = cfg->i2c_cfg.frequency,
                                               .scl_wait_us = 20000,
    };
    ret = i2c_master_bus_add_device(bus, &i2c, &s_ctrl.device);
    if (ret != ESP_OK) {
        goto fail;
    }
    s_ctrl.port = cfg->i2c_cfg.port;
    s_ctrl.address = cfg->i2c_cfg.address;
    s_ctrl.base = (audio_codec_ctrl_if_t) {
        .is_open = audio_ctrl_is_open,
        .get_info = audio_ctrl_info,
        .read_reg = audio_ctrl_read,
        .write_reg = audio_ctrl_write,
    };
    es8389_codec_cfg_t codec = {
        .ctrl_if = &s_ctrl.base,
        .gpio_if = s_gpio,
        .codec_mode = duplex ? ESP_CODEC_DEV_WORK_MODE_BOTH :
        record ? ESP_CODEC_DEV_WORK_MODE_ADC : ESP_CODEC_DEV_WORK_MODE_DAC,
        .pa_pin = cfg->pa_cfg.port,
        .use_mclk = cfg->mclk_enabled,
    };
    s_codec = es8389_codec_new(&codec);
    if (!s_codec) {
        ret = ESP_FAIL;
        goto fail;
    }
    esp_codec_dev_cfg_t dev = {
        .dev_type = duplex ? ESP_CODEC_DEV_TYPE_IN_OUT :
        record ? ESP_CODEC_DEV_TYPE_IN : ESP_CODEC_DEV_TYPE_OUT,
        .codec_if = s_codec,
        .data_if = s_data,
    };
    s_device = esp_codec_dev_new(&dev);
    if (!s_device) {
        ret = ESP_ERR_NO_MEM;
        goto fail;
    }
    int id1 = 0, id0 = 0;
    if (esp_codec_dev_read_reg(s_device, 0xfd, &id1) != ESP_CODEC_DEV_OK ||
            esp_codec_dev_read_reg(s_device, 0xfe, &id0) != ESP_CODEC_DEV_OK ||
            id1 != 0x83 || id0 != 0x89) {
        ret = ESP_ERR_NOT_FOUND;
        goto fail;
    }
    esp_codec_dev_sample_info_t format = {
        .bits_per_sample = 16, .channel = 2, .sample_rate = 16000, .mclk_multiple = 256,
    };
    if (esp_codec_dev_open(s_device, &format) != ESP_CODEC_DEV_OK) {
        ret = ESP_FAIL;
        goto fail;
    }
    s_open = true;
    s_record = record;
    s_duplex = duplex;
    if (record && (!s_codec->set_mic_gain ||
                   s_codec->set_mic_gain(s_codec, cfg->adc_init_gain) != ESP_CODEC_DEV_OK)) {
        ret = ESP_FAIL;
        goto fail;
    }
    if ((!record || duplex) && esp_codec_dev_set_out_vol(s_device, 50) != ESP_CODEC_DEV_OK) {
        ret = ESP_FAIL;
        goto fail;
    }
    return ESP_OK;
fail:
    esp_vision_audio_deinit();
    return ret;
}

esp_err_t esp_vision_audio_init(bool record)
{
    return audio_init(record, false);
}

esp_err_t esp_vision_audio_init_duplex(void)
{
    return audio_init(true, true);
}

esp_err_t esp_vision_audio_restart_capture(void)
{
    if (!s_open || !s_duplex || !s_rx_channel) {
        return ESP_ERR_INVALID_STATE;
    }
    esp_err_t result = i2s_channel_disable(s_rx_channel);
    return result == ESP_OK ? i2s_channel_enable(s_rx_channel) : result;
}

esp_err_t esp_vision_audio_transfer(void *data, size_t size, bool record)
{
    if (!s_open || (!s_duplex && s_record != record)) {
        return ESP_ERR_INVALID_STATE;
    }
    if (!data || !size || size > INT_MAX || size % 4) {
        return ESP_ERR_INVALID_ARG;
    }
    int ret = record ? esp_codec_dev_read(s_device, data, (int)size) :
              esp_codec_dev_write(s_device, data, (int)size);
    return ret == ESP_CODEC_DEV_OK ? ESP_OK : ESP_FAIL;
}

esp_err_t esp_vision_audio_volume(int value)
{
    if (!s_open || (s_record && !s_duplex)) {
        return ESP_ERR_INVALID_STATE;
    }
    if (value < 0 || value > 100) {
        return ESP_ERR_INVALID_ARG;
    }
    return esp_codec_dev_set_out_vol(s_device, value) == ESP_CODEC_DEV_OK ? ESP_OK : ESP_FAIL;
}
