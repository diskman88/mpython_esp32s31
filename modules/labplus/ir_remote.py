# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Polling NEC infrared decoder. Each scan waits for at most one frame."""
import machine
import time


class IRReceiver:
    def __init__(self, pin):
        from mpython import _gpio
        pin = _gpio(pin)
        self.pin = machine.Pin(pin, machine.Pin.IN)
        self._callback = None
        self._last = None
        self._time = 0
        self._repeat = 0

    def set_callback(self, callback=None):
        self._callback = callback

    def _pulse(self, level, timeout):
        return machine.time_pulse_us(self.pin, level, timeout)

    def scan(self):
        now = time.ticks_ms()
        if not 8000 <= self._pulse(0, 30000) <= 10000:
            return False, None, 0, self._time, self._last
        gap = self._pulse(1, 6000)
        if 1800 <= gap <= 2700:
            if self._last is None or time.ticks_diff(now, self._time) > 180:
                return False, None, 0, self._time, self._last
            self._repeat += 1
        elif 3800 <= gap <= 5200:
            bits = 0
            for i in range(32):
                if not 300 <= self._pulse(0, 1300) <= 900:
                    raise ValueError("invalid NEC mark")
                width = self._pulse(1, 2500)
                if 1250 <= width <= 2100:
                    bits |= 1 << i
                elif not 300 <= width <= 900:
                    raise ValueError("invalid NEC space")
            if ((bits ^ (bits >> 8)) & 0xff00ff) != 0xff00ff:
                raise ValueError("invalid NEC inverse bytes")
            self._last = (bits >> 16) & 255
            self._repeat = 0
        else:
            raise ValueError("invalid NEC header")
        self._time = now
        if self._callback:
            self._callback(self._last)
        return True, None, self._repeat, now, self._last
