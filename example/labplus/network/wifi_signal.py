# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import network

sta = network.WLAN(network.STA_IF)
was_active = sta.active()
try:
    sta.active(True)
    rows = sorted(sta.scan(), key=lambda row: row[3], reverse=True)
    for name, _, channel, rssi, *_ in rows[:5]:
        print(name, "channel", channel, "RSSI", rssi)
finally:
    if not was_active:
        sta.active(False)
