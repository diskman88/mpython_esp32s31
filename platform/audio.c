/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 *
 * SPDX-License-Identifier: Apache-2.0
 */
#include "audio.h"

#include <limits.h>
#include "dev_audio_codec.h"
#include "driver/i2s_std.h"
#include "esp_board_manager.h"
#include "esp_board_periph.h"
#include "esp_codec_dev.h"
#include "esp_log.h"

// Board Manager owns the codec, its control bus, PA and data interface.
// ADC and DAC are separate logical devices even on a single duplex chip.
typedef struct {
    const char *name;
    esp_codec_dev_handle_t dev;
    bool initialized;
    bool open;
} audio_endpoint_t;

static audio_endpoint_t input = {.name = "audio_adc"};
static audio_endpoint_t output = {.name = "audio_dac"};
static i2s_chan_handle_t rx_channel;

bool esp_vision_audio_is_open(void)
{
    return input.initialized || output.initialized;
}

static void close_endpoint(audio_endpoint_t *endpoint)
{
    if (!endpoint->initialized) {
        return;
    }
    if (endpoint->open) {
        esp_codec_dev_close(endpoint->dev);
        endpoint->open = false;
    }
    endpoint->dev = NULL;
    esp_err_t ret = esp_board_manager_deinit_device_by_name(endpoint->name);
    if (ret == ESP_OK) {
        endpoint->initialized = false;
    } else {
        ESP_LOGE("audio", "Cannot release %s: %s", endpoint->name, esp_err_to_name(ret));
    }
}

void esp_vision_audio_deinit(void)
{
    rx_channel = NULL;
    close_endpoint(&input);
    close_endpoint(&output);
}

static esp_err_t open_endpoint(audio_endpoint_t *endpoint, bool need_rx_channel)
{
    bool record = endpoint == &input;
    dev_audio_codec_config_t *cfg = NULL;
    esp_err_t ret = esp_board_manager_get_device_config(endpoint->name, (void **)&cfg);
    if (ret != ESP_OK) {
        return ret;
    }
    if (!cfg || !(record ? cfg->adc_enabled : cfg->dac_enabled)) {
        return ESP_ERR_INVALID_STATE;
    }
    ret = esp_board_manager_init_device_by_name(endpoint->name);
    if (ret != ESP_OK) {
        return ret;
    }
    endpoint->initialized = true;
    dev_audio_codec_handles_t *handles = NULL;
    ret = esp_board_manager_get_device_handle(endpoint->name, (void **)&handles);
    if (ret != ESP_OK || !handles || !handles->codec_dev) {
        return ret == ESP_OK ? ESP_ERR_INVALID_STATE : ret;
    }
    endpoint->dev = handles->codec_dev;
    if (need_rx_channel) {
        // Discard stale input after a spoken prompt. Borrow only while ADC is live.
        if (cfg->data_if_type != DEV_AUDIO_CODEC_DATA_IF_TYPE_I2S || !cfg->i2s_cfg.name) {
            return ESP_ERR_NOT_SUPPORTED;
        }
        ret = esp_board_periph_get_handle(cfg->i2s_cfg.name, (void **)&rx_channel);
        if (ret != ESP_OK || !rx_channel) {
            return ret == ESP_OK ? ESP_ERR_INVALID_STATE : ret;
        }
    }
    esp_codec_dev_sample_info_t format = {
        .bits_per_sample = 16, .channel = 2, .sample_rate = 16000, .mclk_multiple = 256,
    };
    if (esp_codec_dev_open(endpoint->dev, &format) != ESP_CODEC_DEV_OK) {
        return ESP_FAIL;
    }
    endpoint->open = true;
    if (record) {
        if (cfg->adc_init_gain && esp_codec_dev_set_in_gain(endpoint->dev, cfg->adc_init_gain) != ESP_CODEC_DEV_OK) {
            return ESP_FAIL;
        }
    } else if (esp_codec_dev_set_out_vol(endpoint->dev, 50) != ESP_CODEC_DEV_OK) {
        return ESP_FAIL;
    }
    return ESP_OK;
}

static esp_err_t audio_init(bool record, bool duplex)
{
    if (esp_vision_audio_is_open()) {
        return ESP_ERR_INVALID_STATE;
    }
    esp_err_t ret = ESP_OK;
    if (!record || duplex) {
        ret = open_endpoint(&output, false);
    }
    if (record && ret == ESP_OK) {
        ret = open_endpoint(&input, duplex);
    }
    if (ret != ESP_OK) {
        esp_vision_audio_deinit();
    }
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
    if (!input.open || !output.open || !rx_channel) {
        return ESP_ERR_INVALID_STATE;
    }
    esp_err_t ret = i2s_channel_disable(rx_channel);
    return ret == ESP_OK ? i2s_channel_enable(rx_channel) : ret;
}

esp_err_t esp_vision_audio_transfer(void *data, size_t size, bool record)
{
    audio_endpoint_t *endpoint = record ? &input : &output;
    if (!endpoint->open) {
        return ESP_ERR_INVALID_STATE;
    }
    if (!data || !size || size > INT_MAX || size % 4) {
        return ESP_ERR_INVALID_ARG;
    }
    int ret = record ? esp_codec_dev_read(endpoint->dev, data, (int)size) :
              esp_codec_dev_write(endpoint->dev, data, (int)size);
    return ret == ESP_CODEC_DEV_OK ? ESP_OK : ESP_FAIL;
}

esp_err_t esp_vision_audio_volume(int value)
{
    if (!output.open) {
        return ESP_ERR_INVALID_STATE;
    }
    if (value < 0 || value > 100) {
        return ESP_ERR_INVALID_ARG;
    }
    return esp_codec_dev_set_out_vol(output.dev, value) == ESP_CODEC_DEV_OK ? ESP_OK : ESP_FAIL;
}
