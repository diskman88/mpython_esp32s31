# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: poll the onboard BOOT button (button_a, GPIO61).
from mpython import button_a
import time

print("Press BOOT; stop with Ctrl+C")
button_a.get_presses()  # Discard presses recorded before this example starts.
last_state = button_a.is_pressed()

while True:
    pressed = button_a.is_pressed()
    if pressed != last_state:
        print("pressed" if pressed else "released", "raw:", button_a.value(), "status:", button_a.status())
        last_state = pressed
    if button_a.was_pressed():  # Returns and clears the press flag.
        print("a press occurred")
    count = button_a.get_presses()  # Returns and clears the accumulated count.
    if count:
        print("presses since last poll:", count)
    time.sleep_ms(50)

# button_a.irq(handler=callback, trigger=Pin.IRQ_FALLING) installs a raw pin
# handler and replaces the built-in event and counting handler. Use the
# event_pressed/event_released callbacks in button_interrupt.py to keep it.
