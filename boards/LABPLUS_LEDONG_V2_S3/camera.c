/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 *
 * SPDX-License-Identifier: Apache-2.0
 */

#include "camera.h"

#include <inttypes.h>
#include <string.h>

#include "esp_board_periph.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/i2c_master.h"
#include "sensors/gc0328/gc0328_settings.h"
#include "esp_err.h"
#include "esp_log.h"

#include "boardconfig.h"
#include "debug.h"

/*
 * esp32-camera uses OpenMV-style PIXFORMAT_* names that conflict with imlib.
 * Keep those names local to this include and expose them with an ESP32_CAMERA_
 * prefix inside this board backend.
 */
#define pixformat_t         esp32_camera_pixformat_t
#define PIXFORMAT_RGB565    ESP32_CAMERA_PIXFORMAT_RGB565
#define PIXFORMAT_YUV422    ESP32_CAMERA_PIXFORMAT_YUV422
#define PIXFORMAT_YUV420    ESP32_CAMERA_PIXFORMAT_YUV420
#define PIXFORMAT_GRAYSCALE ESP32_CAMERA_PIXFORMAT_GRAYSCALE
#define PIXFORMAT_JPEG      ESP32_CAMERA_PIXFORMAT_JPEG
#define PIXFORMAT_RGB888    ESP32_CAMERA_PIXFORMAT_RGB888
#define PIXFORMAT_RAW       ESP32_CAMERA_PIXFORMAT_RAW
#define PIXFORMAT_RGB444    ESP32_CAMERA_PIXFORMAT_RGB444
#define PIXFORMAT_RGB555    ESP32_CAMERA_PIXFORMAT_RGB555
#define PIXFORMAT_RAW8      ESP32_CAMERA_PIXFORMAT_RAW8
#include "cam_hal.h"
#undef pixformat_t
#undef PIXFORMAT_RGB565
#undef PIXFORMAT_YUV422
#undef PIXFORMAT_YUV420
#undef PIXFORMAT_GRAYSCALE
#undef PIXFORMAT_JPEG
#undef PIXFORMAT_RGB888
#undef PIXFORMAT_RAW
#undef PIXFORMAT_RGB444
#undef PIXFORMAT_RGB555
#undef PIXFORMAT_RAW8

#ifndef CMSIS_MCU_H
#define CMSIS_MCU_H "cmsis_compiler.h"
#endif

#ifndef NO_QSTR
#include "imlib.h"
#endif

typedef struct {
    bool initialized;
    bool hmirror;
    bool vflip;
    uint32_t raw_input_width;
    uint32_t raw_input_height;
    uint32_t active_input_width;
    uint32_t active_input_height;
    uint32_t active_input_offset_x;
    uint32_t active_input_offset_y;
    uint32_t width;
    uint32_t height;
    pixformat_t output_pixfmt;
} esp_vision_camera_context_t;

static esp_vision_camera_context_t s_camera = {
    .width = ESP_VISION_CAMERA_OUTPUT_QVGA_WIDTH,
    .height = ESP_VISION_CAMERA_OUTPUT_QVGA_HEIGHT,
    .output_pixfmt = PIXFORMAT_RGB565,
};

static void esp_vision_camera_set_dimensions(uint32_t width, uint32_t height)
{
    s_camera.raw_input_width = 320;
    s_camera.raw_input_height = 240;
    s_camera.active_input_width = 320;
    s_camera.active_input_height = 240;
    s_camera.active_input_offset_x = 0;
    s_camera.active_input_offset_y = 0;
    s_camera.width = width;
    s_camera.height = height;
}

static void esp_vision_camera_set_defaults(void)
{
    esp_vision_camera_set_dimensions(ESP_VISION_CAMERA_OUTPUT_QVGA_WIDTH,
                                     ESP_VISION_CAMERA_OUTPUT_QVGA_HEIGHT);
    s_camera.output_pixfmt = PIXFORMAT_RGB565;
}

void esp_vision_camera_init0(void)
{
    if (!esp_vision_camera_is_vm_task()) {
        return;
    }
    esp_vision_camera_invalidate_observed_frame();
    esp_vision_camera_deinit();
    memset(&s_camera, 0, sizeof(s_camera));
    esp_vision_camera_set_defaults();
}

static size_t esp_vision_camera_bpp(uint32_t pixfmt)
{
    switch (pixfmt) {
    case PIXFORMAT_GRAYSCALE:
        return sizeof(uint8_t);
    case PIXFORMAT_RGB565:
        return sizeof(uint16_t);
    default:
        return 0;
    }
}

static size_t esp_vision_camera_output_size(uint32_t width, uint32_t height, uint32_t pixfmt)
{
    return (size_t)width * (size_t)height * esp_vision_camera_bpp(pixfmt);
}

// Use the pinned esp32-camera DVP HAL only. Its sensor probe does not know
// GC0328 and must not install or delete a driver on the shared I2C0 bus.
static const camera_config_t dvp = {
    .pin_pwdn = -1, .pin_reset = -1, .pin_sccb_sda = -1, .pin_sccb_scl = -1,
    .pin_xclk = 47, .pin_pclk = 48, .pin_vsync = 34, .pin_href = 33,
    .pin_d0 = 10, .pin_d1 = 11, .pin_d2 = 12, .pin_d3 = 13,
    .pin_d4 = 14, .pin_d5 = 15, .pin_d6 = 17, .pin_d7 = 18,
    .xclk_freq_hz = 20000000, .pixel_format = ESP32_CAMERA_PIXFORMAT_YUV422,
    .frame_size = FRAMESIZE_QVGA, .fb_count = 1,
    .fb_location = CAMERA_FB_IN_PSRAM, .grab_mode = CAMERA_GRAB_WHEN_EMPTY,
};

static esp_err_t configure_sensor(i2c_master_dev_handle_t dev)
{
    uint8_t page[] = {0xfe, 0};
    uint8_t reg = 0xf0, id = 0;
    esp_err_t ret = i2c_master_transmit(dev, page, sizeof(page), 100);
    if (ret == ESP_OK) {
        ret = i2c_master_transmit(dev, &reg, 1, 100);
    }
    if (ret == ESP_OK) {
        ret = i2c_master_receive(dev, &id, 1, 100);
    }
    if (ret != ESP_OK || id != ESP_VISION_CAMERA_SENSOR_ID) {
        return ret == ESP_OK ? ESP_ERR_NOT_FOUND : ret;
    }
    for (size_t i = 0; i < sizeof(gc0328_default_regs) / sizeof(gc0328_default_regs[0]); ++i) {
        const uint8_t *pair = gc0328_default_regs[i];
        if (pair[0] == GC0328_REG_DELAY) {
            vTaskDelay(pdMS_TO_TICKS(pair[1]));
            continue;
        }
        ret = i2c_master_transmit(dev, pair, 2, 100);
        if (ret != ESP_OK) {
            break;
        }
    }
    return ret;
}

static esp_err_t start_sensor(void)
{
    i2c_master_bus_handle_t bus = NULL;
    esp_err_t ret = esp_board_periph_ref_handle("i2c_master", (void **)&bus);
    if (ret != ESP_OK) {
        return ret;
    }
    const i2c_device_config_t config = {
        .device_address = 0x21, .dev_addr_length = I2C_ADDR_BIT_LEN_7, .scl_speed_hz = 100000,
    };
    i2c_master_dev_handle_t dev = NULL;
    ret = i2c_master_bus_add_device(bus, &config, &dev);
    if (ret == ESP_OK) {
        ret = configure_sensor(dev);
        esp_err_t removed = i2c_master_bus_rm_device(dev);
        if (ret == ESP_OK) {
            ret = removed;
        }
    }
    esp_err_t released = esp_board_periph_unref_handle("i2c_master");
    return ret == ESP_OK ? released : ret;
}

esp_err_t esp_vision_camera_get_framesize_dimensions(esp_vision_camera_framesize_t framesize,
                                                     uint32_t *width,
                                                     uint32_t *height)
{
    if ((width == NULL) || (height == NULL)) {
        return ESP_ERR_INVALID_ARG;
    }

    switch (framesize) {
    case ESP_VISION_CAMERA_FRAMESIZE_QQVGA:
        *width = ESP_VISION_CAMERA_OUTPUT_QQVGA_WIDTH;
        *height = ESP_VISION_CAMERA_OUTPUT_QQVGA_HEIGHT;
        return ESP_OK;
    case ESP_VISION_CAMERA_FRAMESIZE_QVGA:
        *width = ESP_VISION_CAMERA_OUTPUT_QVGA_WIDTH;
        *height = ESP_VISION_CAMERA_OUTPUT_QVGA_HEIGHT;
        return ESP_OK;
    default:
        return ESP_ERR_NOT_SUPPORTED;
    }
}

esp_err_t esp_vision_camera_init(void)
{
    if (!esp_vision_camera_is_vm_task()) {
        return ESP_ERR_INVALID_STATE;
    }
    if (s_camera.initialized) {
        return ESP_OK;
    }

    if ((s_camera.width == 0) || (s_camera.height == 0) || (s_camera.output_pixfmt == PIXFORMAT_INVALID)) {
        esp_vision_camera_set_defaults();
    }

    esp_err_t ret = cam_init(&dvp);
    if (ret != ESP_OK) {
        return ret;
    }
    vTaskDelay(pdMS_TO_TICKS(30));
    ret = start_sensor();
    if (ret != ESP_OK) {
        cam_deinit();
        return ret;
    }
    // cam_config unwinds the HAL itself when DMA allocation fails.
    ret = cam_config(&dvp, FRAMESIZE_QVGA, ESP_VISION_CAMERA_SENSOR_ID);
    if (ret == ESP_OK) {
        cam_start();
        s_camera.initialized = true;
    }
    return ret;
}

void esp_vision_camera_deinit(void)
{
    if (!esp_vision_camera_is_vm_task()) {
        return;
    }
    esp_vision_camera_invalidate_observed_frame();
    if (s_camera.initialized) {
        cam_deinit();
        s_camera.initialized = false;
    }
}

bool esp_vision_camera_is_ready(void)
{
    return s_camera.initialized &&
           (s_camera.width != 0) &&
           (s_camera.height != 0);
}

esp_err_t esp_vision_camera_set_pixformat(uint32_t pixfmt)
{
    if (!esp_vision_camera_is_vm_task()) {
        return ESP_ERR_INVALID_STATE;
    }
    if (pixfmt != esp_vision_camera_get_pixformat()) {
        esp_vision_camera_invalidate_observed_frame();
    }
    if ((pixfmt != PIXFORMAT_RGB565) && (pixfmt != PIXFORMAT_GRAYSCALE)) {
        return ESP_ERR_NOT_SUPPORTED;
    }

    s_camera.output_pixfmt = (pixformat_t)pixfmt;
    return ESP_OK;
}

uint32_t esp_vision_camera_get_pixformat(void)
{
    return s_camera.output_pixfmt;
}

esp_err_t esp_vision_camera_set_framesize(esp_vision_camera_framesize_t framesize)
{
    if (!esp_vision_camera_is_vm_task()) {
        return ESP_ERR_INVALID_STATE;
    }
    uint32_t observed_width = 0;
    uint32_t observed_height = 0;
    if ((esp_vision_camera_get_framesize_dimensions(framesize, &observed_width, &observed_height) == ESP_OK) &&
            ((observed_width != esp_vision_camera_get_width()) ||
             (observed_height != esp_vision_camera_get_height()))) {
        esp_vision_camera_invalidate_observed_frame();
    }
    uint32_t width = 0;
    uint32_t height = 0;
    esp_err_t ret = esp_vision_camera_get_framesize_dimensions(framesize, &width, &height);
    if (ret != ESP_OK) {
        return ret;
    }

    esp_vision_camera_set_dimensions(width, height);
    return ESP_OK;
}

uint32_t esp_vision_camera_get_width(void)
{
    return s_camera.width;
}

uint32_t esp_vision_camera_get_height(void)
{
    return s_camera.height;
}

esp_err_t esp_vision_camera_set_hmirror(bool enable)
{
    if (!esp_vision_camera_is_vm_task()) {
        return ESP_ERR_INVALID_STATE;
    }
    if (enable != esp_vision_camera_get_hmirror()) {
        esp_vision_camera_invalidate_observed_frame();
    }
    s_camera.hmirror = enable;

    return ESP_OK;
}

bool esp_vision_camera_get_hmirror(void)
{
    return s_camera.hmirror;
}

esp_err_t esp_vision_camera_set_vflip(bool enable)
{
    if (!esp_vision_camera_is_vm_task()) {
        return ESP_ERR_INVALID_STATE;
    }
    if (enable != esp_vision_camera_get_vflip()) {
        esp_vision_camera_invalidate_observed_frame();
    }
    s_camera.vflip = enable;

    return ESP_OK;
}

bool esp_vision_camera_get_vflip(void)
{
    return s_camera.vflip;
}

uint32_t esp_vision_camera_get_sensor_id(void)
{
    return ESP_VISION_CAMERA_SENSOR_ID;
}

size_t esp_vision_camera_frame_size(void)
{
    return esp_vision_camera_output_size(s_camera.width, s_camera.height, s_camera.output_pixfmt);
}

esp_err_t esp_vision_camera_capture_into(uint8_t *pixels, size_t pixels_size)
{
    if (!esp_vision_camera_is_vm_task()) {
        return ESP_ERR_INVALID_STATE;
    }
    if ((pixels == NULL) || !esp_vision_camera_is_ready()) {
        return ESP_ERR_INVALID_STATE;
    }

    size_t expected_size = esp_vision_camera_frame_size();
    if ((expected_size == 0) || (pixels_size < expected_size)) {
        return ESP_ERR_INVALID_SIZE;
    }

    camera_fb_t *fb = cam_take(pdMS_TO_TICKS(1500));
    if (!fb) {
        return ESP_ERR_TIMEOUT;
    }
    if (!fb->buf || fb->len < 320 * 240 * 2) {
        cam_give(fb);
        return ESP_ERR_INVALID_SIZE;
    }
    // One input frame, with optional 2:1 subsampling directly into OpenMV storage.
    unsigned step = 320 / s_camera.width;
    for (unsigned y = 0; y < s_camera.height; ++y) {
        unsigned row = s_camera.vflip ? s_camera.height - y - 1 : y;
        const uint8_t *line = fb->buf + row * step * 640;
        for (unsigned x = 0; x < s_camera.width; ++x) {
            unsigned col = (s_camera.hmirror ? s_camera.width - x - 1 : x) * step;
            const uint8_t *pair = line + (col & ~1U) * 2;
            uint8_t luma = line[col * 2];
            unsigned offset = y * s_camera.width + x;
            if (s_camera.output_pixfmt == PIXFORMAT_GRAYSCALE) {
                pixels[offset] = luma;
            } else {
                ((uint16_t *)pixels)[offset] = imlib_yuv_to_rgb(luma, pair[1] - 128, pair[3] - 128);
            }
        }
    }
    cam_give(fb);
    return ESP_OK;
}

esp_err_t esp_vision_camera_snapshot(image_t *img, uint8_t *pixels, size_t pixels_size)
{
    if (img == NULL) {
        return ESP_ERR_INVALID_ARG;
    }

    esp_err_t ret = esp_vision_camera_capture(pixels, pixels_size);
    if (ret != ESP_OK) {
        return ret;
    }

    img->w = s_camera.width;
    img->h = s_camera.height;
    img->pixfmt = s_camera.output_pixfmt;
    img->size = 0;
    img->_raw = NULL;
    img->pixels = pixels;
    return ESP_OK;
}

esp_err_t esp_vision_camera_get_status(esp_vision_camera_status_t *status)
{
    if (status == NULL) {
        return ESP_ERR_INVALID_ARG;
    }

    status->ready = esp_vision_camera_is_ready();
    status->sensor_id = ESP_VISION_CAMERA_SENSOR_ID;
    status->raw_input_width = s_camera.raw_input_width;
    status->raw_input_height = s_camera.raw_input_height;
    status->active_input_width = s_camera.active_input_width;
    status->active_input_height = s_camera.active_input_height;
    status->active_input_offset_x = s_camera.active_input_offset_x;
    status->active_input_offset_y = s_camera.active_input_offset_y;
    status->width = s_camera.width;
    status->height = s_camera.height;
    status->pixfmt = s_camera.output_pixfmt;
    status->hmirror = s_camera.hmirror;
    status->vflip = s_camera.vflip;
    return ESP_OK;
}
