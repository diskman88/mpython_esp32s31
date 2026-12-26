/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 *
 * SPDX-License-Identifier: Apache-2.0
 */

#ifndef ESP_VISION_BOARD_CONFIG_H
#define ESP_VISION_BOARD_CONFIG_H

#define ESP_VISION_BOARD_ARCH                  "ESP32S3"
#define ESP_VISION_BOARD_TYPE                  "LABPLUS_MPYTHON_V3_S3"
#define ESP_VISION_PORT_ESP32                       (1)

#define ESP_VISION_IMLIB_PROFILER_ENABLE            (0)
#define ESP_VISION_IMLIB_GPU_ENABLE                 (0)
#define ESP_VISION_IMLIB_JPEG_CODEC_ENABLE          (0)

#define ESP_VISION_CACHE_LINE_SIZE                  (32)
#define ESP_VISION_ALLOC_ALIGNMENT                  (ESP_VISION_CACHE_LINE_SIZE)
#define ESP_VISION_DMA_ALIGNMENT                    (ESP_VISION_CACHE_LINE_SIZE)

#define ESP_VISION_JPEG_QUALITY_LOW                 (60)
#define ESP_VISION_JPEG_QUALITY_HIGH                (60)
#define ESP_VISION_JPEG_QUALITY_THRESHOLD           (320 * 240 * 2)

#define ESP_VISION_BOARD_SOFT_RESET                 esp_vision_labplus_soft_reset
#define ESP_VISION_ENABLE_R1_STOP                   (1)
#define ESP_VISION_IR_RX_GPIO                      (47)
#define ESP_VISION_ENABLE_MICROBIT_SHIELD_STOP      (1)

/* JD9853 in landscape orientation. Wiring is in bmgr/. */
#define ESP_VISION_LCD_LVGL_SPI                     (1)
#define ESP_VISION_LCD_WIDTH                        (320)
#define ESP_VISION_LCD_HEIGHT                       (172)

/* EV-MUX v4 physical defaults and background Wi-Fi/TCP policy.
 * Native/Hosted WLAN is enabled separately in the port/IDF configuration.
 * Factory credentials apply only when no saved NVS profile exists.
 */
#define ESP_VISION_ENABLE_BACKGROUND_NETWORK       (1)
#define ESP_VISION_WIFI_DEFAULT_SSID                ""
#define ESP_VISION_WIFI_DEFAULT_PASSWORD            ""
#define ESP_VISION_TRANSPORT_DEFAULT_SINK          "usb"
#define ESP_VISION_TRANSPORT_FALLBACK_SINK         "usb"
#define ESP_VISION_ENABLE_TCP_TRANSPORT            (1)
#define ESP_VISION_TCP_PORT                        (3232)

#endif /* ESP_VISION_BOARD_CONFIG_H */
