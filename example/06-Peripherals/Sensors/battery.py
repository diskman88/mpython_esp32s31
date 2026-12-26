# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max and Ledong V2: read battery voltage from the onboard STM8 controller.
from mpython import battery, deinit
import time

# To request power-off explicitly: from mpython import power_off; power_off()
try:
    while True:
        print("Battery (mV):", battery.voltage())
        time.sleep_ms(1000)
finally:
    deinit()
