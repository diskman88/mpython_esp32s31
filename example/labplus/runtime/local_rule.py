# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

from smart_home_rules import SmartHomeRules
from mpython import button_a
import time

rules = SmartHomeRules()
rules.add_event("held", button_a.is_pressed, "==", True, lambda: print("pressed"),
                debounce_ms=200, cooldown_ms=1000)
start = time.ticks_ms()
while time.ticks_diff(time.ticks_ms(), start) < 15000:
    rules.tick()
    time.sleep_ms(20)
