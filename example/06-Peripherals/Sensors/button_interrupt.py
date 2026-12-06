# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: handle debounced BOOT button interrupts via callbacks.
from mpython import button_a
import time


def on_pressed(pin):
    print("pressed, GPIO level:", pin.value())


def on_released(pin):
    print("released, GPIO level:", pin.value())


previous_pressed = button_a.event_pressed
previous_released = button_a.event_released
button_a.event_pressed = on_pressed
button_a.event_released = on_released

try:
    print("Press BOOT; stop with Ctrl+C")
    while True:
        time.sleep_ms(100)
finally:
    button_a.event_pressed = previous_pressed
    button_a.event_released = previous_released
