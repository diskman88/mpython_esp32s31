/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 *
 * SPDX-License-Identifier: Apache-2.0
 */

#include "sdcard.h"

// Storage status queries card presence even when the SD driver is disabled.
bool esp_vision_board_sdcard_is_present(void)
{
    return false;
}
