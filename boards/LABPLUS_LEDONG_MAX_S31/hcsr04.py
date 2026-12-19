# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""HC-SR04 with raw GPIO numbers on the Ledong Max expansion connector."""
import machine
from _lp_hcsr04 import HCSR04 as _Driver
from mpython import _gpio


class HCSR04(_Driver):
    def __init__(self, trigger_pin, echo_pin, echo_timeout_us=30000):
        trigger_pin = _gpio(trigger_pin)
        echo_pin = _gpio(echo_pin)
        if trigger_pin == echo_pin:
            raise ValueError("use two distinct expansion GPIOs")
        if not isinstance(echo_timeout_us, int) or echo_timeout_us <= 0:
            raise ValueError("invalid echo timeout")
        echo = machine.Pin(echo_pin, machine.Pin.IN)
        trigger = machine.Pin(trigger_pin, machine.Pin.OUT, value=0)
        super().__init__(trigger, echo, machine.time_pulse_us, echo_timeout_us)
