# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""HC-SR04 with raw GPIO numbers."""
import machine
import time


class HCSR04:
    def __init__(self, trigger_pin, echo_pin, echo_timeout_us=30000):
        from mpython import _gpio
        trigger_pin = _gpio(trigger_pin)
        echo_pin = _gpio(echo_pin)
        if trigger_pin == echo_pin:
            raise ValueError("use two distinct expansion GPIOs")
        if not isinstance(echo_timeout_us, int) or echo_timeout_us <= 0:
            raise ValueError("invalid echo timeout")
        self.echo = machine.Pin(echo_pin, machine.Pin.IN)
        self.trigger = machine.Pin(trigger_pin, machine.Pin.OUT, value=0)
        self.echo_timeout_us = echo_timeout_us

    def distance_mm(self):
        return self._pulse() * 100 // 582

    def distance_cm(self):
        return self._pulse() / 58.2

    def _pulse(self):
        self.trigger.value(0)
        time.sleep_us(5)
        self.trigger.value(1)
        try:
            time.sleep_us(10)
        finally:
            self.trigger.value(0)
        duration = machine.time_pulse_us(self.echo, 1, self.echo_timeout_us)
        if duration < 0:
            raise OSError("HC-SR04 echo timeout")
        return duration
