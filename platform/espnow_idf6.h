// SPDX-FileCopyrightText: 2026 Labplus
// SPDX-License-Identifier: Apache-2.0

#pragma once

// IDF 6 offers only per-peer rates. The pinned MicroPython port exposes a
// global config(rate=...), which cannot be applied to future peers. Propagate
// an explicit error through its existing check_esp_err() call.
#define esp_wifi_config_espnow_rate(interface, rate) ESP_ERR_NOT_SUPPORTED
