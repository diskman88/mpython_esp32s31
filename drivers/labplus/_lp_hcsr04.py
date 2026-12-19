# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import time


class HCSR04:
    def __init__(self, trigger, echo, pulse_us, echo_timeout_us):
        self.trigger = trigger
        self.echo = echo
        self._pulse_us = pulse_us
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
        duration = self._pulse_us(self.echo, 1, self.echo_timeout_us)
        if duration < 0:
            raise OSError("HC-SR04 echo timeout")
        return duration
