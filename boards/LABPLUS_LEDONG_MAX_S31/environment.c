/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0
 */
#include <string.h>
#include "environment.h"
#include "esp_board_periph.h"
#include "qmi8658.h"
#include "spl06.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static qmi8658_dev_t s_imu;
static spl06_t s_barometer;
static bool s_imu_bus;
static bool s_baro_bus;
static bool s_imu_open;
typedef struct {
    i2c_master_dev_handle_t device;
    bool bus_acquired;
    bool open;
} board_sensor_t;
static board_sensor_t s_magnetometer;
static board_sensor_t s_light;
static uint8_t s_light_gain;

static esp_err_t sensor_read(board_sensor_t *sensor, uint8_t reg, uint8_t *data, size_t length)
{
    return i2c_master_transmit_receive(sensor->device, &reg, 1, data, length, 100);
}

static esp_err_t sensor_write(board_sensor_t *sensor, uint8_t reg, uint8_t value)
{
    uint8_t data[] = {reg, value};
    return i2c_master_transmit(sensor->device, data, sizeof(data), 100);
}

static esp_err_t sensor_close(board_sensor_t *sensor)
{
    sensor->open = false;
    if (sensor->device) {
        esp_err_t ret = i2c_master_bus_rm_device(sensor->device);
        if (ret != ESP_OK) {
            return ret;
        }
        sensor->device = NULL;
    }
    if (sensor->bus_acquired) {
        esp_err_t ret = esp_board_periph_unref_handle("i2c_master");
        if (ret != ESP_OK) {
            return ret;
        }
        sensor->bus_acquired = false;
    }
    return ESP_OK;
}

static esp_err_t sensor_open(board_sensor_t *sensor, uint8_t address, uint8_t id_reg, uint8_t expected)
{
    if (sensor->bus_acquired) {
        return ESP_ERR_INVALID_STATE;
    }
    i2c_master_bus_handle_t bus = NULL;
    esp_err_t ret = esp_board_periph_ref_handle("i2c_master", (void **)&bus);
    if (ret != ESP_OK) {
        return ret;
    }
    sensor->bus_acquired = true;
    i2c_device_config_t config = {
        .dev_addr_length = I2C_ADDR_BIT_LEN_7,
        .device_address = address,
        .scl_speed_hz = 100000,
    };
    ret = i2c_master_bus_add_device(bus, &config, &sensor->device);
    if (ret == ESP_OK) {
        uint8_t id;
        ret = sensor_read(sensor, id_reg, &id, 1);
        if (ret == ESP_OK && id != expected) {
            ret = ESP_ERR_NOT_FOUND;
        }
    }
    if (ret != ESP_OK) {
        (void)sensor_close(sensor);
    }
    return ret;
}

esp_err_t esp_vision_magnetometer_init(void)
{
    esp_err_t ret = sensor_open(&s_magnetometer, 0x30, 0x39, 0x10);
    if (ret != ESP_OK) {
        return ret;
    }
    /* Automatic set/reset with every on-demand measurement. */
    ret = sensor_write(&s_magnetometer, 0x1b, 0x20);
    if (ret != ESP_OK) {
        (void)sensor_close(&s_magnetometer);
        return ret;
    }
    s_magnetometer.open = true;
    return ESP_OK;
}

esp_err_t esp_vision_magnetometer_read(float values[3])
{
    if (!s_magnetometer.open) {
        return ESP_ERR_INVALID_STATE;
    }
    esp_err_t ret = sensor_write(&s_magnetometer, 0x1b, 0x21);
    if (ret != ESP_OK) {
        return ret;
    }
    for (int i = 0; i < 30; i++) {
        vTaskDelay(pdMS_TO_TICKS(2));
        uint8_t status;
        ret = sensor_read(&s_magnetometer, 0x18, &status, 1);
        if (ret != ESP_OK) {
            return ret;
        }
        if (status & 0x40) {
            uint8_t data[9];
            ret = sensor_read(&s_magnetometer, 0x00, data, sizeof(data));
            if (ret != ESP_OK) {
                return ret;
            }
            for (int axis = 0; axis < 3; axis++) {
                uint32_t raw = ((uint32_t)data[axis * 2] << 12) | ((uint32_t)data[axis * 2 + 1] << 4) | (data[axis + 6] >> 4);
                values[axis] = ((int32_t)raw - 524288) * 0.00625f;
            }
            return ESP_OK;
        }
    }
    return ESP_ERR_TIMEOUT;
}

esp_err_t esp_vision_magnetometer_deinit(void)
{
    return sensor_close(&s_magnetometer);
}

esp_err_t esp_vision_light_init(uint8_t gain)
{
    if (gain > 4) {
        return ESP_ERR_INVALID_ARG;
    }
    esp_err_t ret = sensor_open(&s_light, 0x53, 0x06, 0xb1);
    if (ret != ESP_OK) {
        return ret;
    }
    /* 18-bit, 100 ms integration and rate; 3x gain. */
    ret = sensor_write(&s_light, 0x04, 0x22);
    if (ret == ESP_OK) {
        ret = sensor_write(&s_light, 0x05, gain);
    }
    if (ret == ESP_OK) {
        ret = sensor_write(&s_light, 0x00, 0x02);
    }
    if (ret != ESP_OK) {
        (void)sensor_close(&s_light);
        return ret;
    }
    vTaskDelay(pdMS_TO_TICKS(120));
    s_light.open = true;
    s_light_gain = gain;
    return ESP_OK;
}

esp_err_t esp_vision_light_read(float *lux, uint32_t *raw)
{
    if (!s_light.open) {
        return ESP_ERR_INVALID_STATE;
    }
    uint8_t data[3];
    esp_err_t ret = sensor_read(&s_light, 0x0d, data, sizeof(data));
    if (ret != ESP_OK) {
        return ret;
    }
    *raw = ((uint32_t)(data[2] & 0x0f) << 16) | ((uint32_t)data[1] << 8) | data[0];
    static const float gains[] = {1, 3, 6, 9, 18};
    *lux = *raw * 0.6f / gains[s_light_gain];
    return ESP_OK;
}

esp_err_t esp_vision_light_deinit(void)
{
    esp_err_t ret = ESP_OK;
    if (s_light.open) {
        ret = sensor_write(&s_light, 0x00, 0x00);
    }
    esp_err_t cleanup = sensor_close(&s_light);
    return ret != ESP_OK ? ret : cleanup;
}

esp_err_t esp_vision_imu_deinit(void)
{
    s_imu_open = false;
    if (s_imu.dev_handle) {
        esp_err_t ret = i2c_master_bus_rm_device(s_imu.dev_handle);
        if (ret != ESP_OK) {
            return ret;
        }
        memset(&s_imu, 0, sizeof(s_imu));
    }
    if (s_imu_bus) {
        esp_err_t ret = esp_board_periph_unref_handle("i2c_master");
        if (ret != ESP_OK) {
            return ret;
        }
        s_imu_bus = false;
    }
    return ESP_OK;
}

esp_err_t esp_vision_imu_init(uint8_t address)
{
    if (address != QMI8658_ADDRESS_LOW && address != QMI8658_ADDRESS_HIGH) {
        return ESP_ERR_INVALID_ARG;
    }
    if (s_imu_bus) {
        return ESP_ERR_INVALID_STATE;
    }
    i2c_master_bus_handle_t bus = NULL;
    esp_err_t ret = esp_board_periph_ref_handle("i2c_master", (void **)&bus);
    if (ret != ESP_OK) {
        return ret;
    }
    s_imu_bus = true;
    ret = qmi8658_init(&s_imu, bus, address);
    if (ret != ESP_OK) {
        (void)esp_vision_imu_deinit();
        return ret;
    }
    qmi8658_set_accel_unit_mps2(&s_imu, true);
    qmi8658_set_gyro_unit_dps(&s_imu, true);
    s_imu_open = true;
    return ESP_OK;
}

esp_err_t esp_vision_imu_read(float values[7])
{
    if (!s_imu_open) {
        return ESP_ERR_INVALID_STATE;
    }
    esp_err_t ret = qmi8658_read_accel(&s_imu, &values[0], &values[1], &values[2]);
    if (ret != ESP_OK) {
        return ret;
    }
    ret = qmi8658_read_gyro(&s_imu, &values[3], &values[4], &values[5]);
    if (ret != ESP_OK) {
        return ret;
    }
    return qmi8658_read_temp(&s_imu, &values[6]);
}

esp_err_t esp_vision_imu_configure(bool gyro, bool range, uint8_t value)
{
    if (!s_imu_open) {
        return ESP_ERR_INVALID_STATE;
    }
    if ((range && value > (gyro ? 7 : 3)) ||
            (!range && (value > 15 || (gyro && value > 8) || (!gyro && value > 8 && value < 12)))) {
        return ESP_ERR_INVALID_ARG;
    }
    uint8_t reg = gyro ? QMI8658_CTRL3 : QMI8658_CTRL2;
    uint8_t current;
    esp_err_t ret = qmi8658_read_register(&s_imu, reg, &current, 1);
    if (ret != ESP_OK) {
        return ret;
    }
    uint8_t next = range ? ((current & 0x8f) | (value << 4)) : ((current & 0xf0) | value);
    ret = qmi8658_write_register(&s_imu, reg, next);
    if (ret == ESP_OK && range) {
        if (gyro) {
            s_imu.gyro_lsb_div = 2048 >> value;
        } else {
            s_imu.accel_lsb_div = 16384 >> value;
        }
    }
    return ret;
}

esp_err_t esp_vision_barometer_deinit(void)
{
    if (s_barometer.i2c_dev) {
        esp_err_t ret = spl06_deinit(&s_barometer);
        if (ret != ESP_OK) {
            return ret;
        }
    }
    if (s_baro_bus) {
        esp_err_t ret = esp_board_periph_unref_handle("i2c_master");
        if (ret != ESP_OK) {
            return ret;
        }
        s_baro_bus = false;
    }
    return ESP_OK;
}

esp_err_t esp_vision_barometer_init(uint8_t address)
{
    if (address != SPL06_I2C_ADDRESS_LOW && address != SPL06_I2C_ADDRESS_HIGH) {
        return ESP_ERR_INVALID_ARG;
    }
    if (s_baro_bus) {
        return ESP_ERR_INVALID_STATE;
    }
    i2c_master_bus_handle_t bus = NULL;
    esp_err_t ret = esp_board_periph_ref_handle("i2c_master", (void **)&bus);
    if (ret != ESP_OK) {
        return ret;
    }
    s_baro_bus = true;
    spl06_config_t config;
    spl06_init_default_config(&config);
    config.i2c_address = address;
    ret = spl06_init(&s_barometer, bus, &config);
    if (ret != ESP_OK) {
        (void)esp_vision_barometer_deinit();
        return ret;
    }
    return ESP_OK;
}

esp_err_t esp_vision_barometer_read(float *temperature, float *pressure)
{
    if (!s_barometer.initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    return spl06_read_temperature_pressure(&s_barometer, temperature, pressure);
}

void esp_vision_environment_deinit(void)
{
    (void)esp_vision_magnetometer_deinit();
    (void)esp_vision_light_deinit();
    (void)esp_vision_imu_deinit();
    (void)esp_vision_barometer_deinit();
}
