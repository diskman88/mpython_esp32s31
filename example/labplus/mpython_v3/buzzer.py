# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import time
from machine import PWM, Pin
from mpython import BUZZER_PIN

tone = PWM(Pin(BUZZER_PIN), freq=440, duty_u16=2048)
try:
    time.sleep_ms(200)
finally:
    tone.deinit()
    Pin(BUZZER_PIN, Pin.OUT, value=0)
