# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Polling NEC infrared decoder. Each scan waits for at most one frame."""
import machine
try:
    import utime as time
except ImportError:
    import time


class IRReceiver:
    def __init__(self, pin, extended=False):
        """Enable extended for NEC remotes with a 16-bit address."""
        self._gpio = pin
        self._native = None
        self._extended = extended
        self._edges = None
        if hasattr(pin, "read_digital"):  # micro:bit edge pin
            pin.read_digital()
            self.pin = pin
        else:
            from mpython import _gpio
            self.pin = machine.Pin(_gpio(pin), machine.Pin.IN)
        self._callback = None
        self.address = None
        self._last = None
        self._time = 0
        self._repeat = 0

    def set_callback(self, callback=None):
        self._callback = callback

    def _pulse(self, level, timeout):
        return machine.time_pulse_us(self.pin, level, timeout)

    def start_capture(self):
        """Buffer falling edges during display and sensor work on ESP32."""
        if self._native is not None or self._edges is not None:
            return
        self._prev = self._frame_tick = None
        self._count = -1
        self._last = None
        try:
            import _ir_edges
        except ImportError:
            _ir_edges = None
        if _ir_edges is not None and self._gpio == _ir_edges.gpio:
            if self.pin.irq().trigger():
                raise OSError("IR pin IRQ busy")
            _ir_edges.start(self._gpio)
            self._native = _ir_edges
            return
        self._edges = [0] * 128
        self._head = self._tail = 0
        try:
            self.pin.irq(handler=self._edge, trigger=machine.Pin.IRQ_FALLING)
        except Exception:
            self._edges = None
            raise

    def deinit(self):
        if self._native is not None:
            self._native.stop()
            self._native = None
        if self._edges is not None:
            self.pin.irq(handler=None)
            self._edges = None

    def _edge(self, pin):
        if self._edges is not None:
            self._edges[self._head & 127] = time.ticks_us()
            self._head += 1

    def _buffered(self):
        for _ in range(256):
            if self._native is not None:
                tick = self._native.pop()
                if tick is None:
                    break
            elif self._head == self._tail:
                break
            elif self._head - self._tail > 128:
                self._tail = self._head - 128
                tick = -1
            else:
                tick = self._edges[self._tail & 127]
                self._tail += 1
            if tick == -1:
                self._prev = self._frame_tick = self._last = None
                self._count = -1
                continue
            width = time.ticks_diff(tick, self._prev) if self._prev is not None else 0
            self._prev = tick
            if 12600 <= width <= 14400:
                self._frame_tick = None
                self._count = self._bits = 0
            elif 10500 <= width <= 12000:
                self._count = -1
                if self._frame_tick is None or not 0 < time.ticks_diff(tick, self._frame_tick) <= 180000:
                    continue
                self._frame_tick = tick
                return self._accept(None, time.ticks_ms())
            elif self._count >= 0:
                if 1750 <= width <= 2750:
                    self._bits |= 1 << self._count
                elif not 650 <= width <= 1550:
                    self._count = -1
                    continue
                self._count += 1
                if self._count == 32:
                    self._count = -1
                    event = self._accept(self._bits, time.ticks_ms())
                    self._frame_tick = tick
                    return event
        return False, None, 0, self._time, self._last

    def scan(self):
        if self._native is not None or self._edges is not None:
            return self._buffered()
        now = time.ticks_ms()
        if not 8000 <= self._pulse(0, 30000) <= 10000:
            return False, None, 0, self._time, self._last
        gap = self._pulse(1, 6000)
        if 1800 <= gap <= 2700:
            return self._accept(None, now)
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
            return self._accept(bits, now)
        raise ValueError("invalid NEC header")

    def _accept(self, bits, now):
        if bits is None:
            if self._last is None or time.ticks_diff(now, self._time) > 180:
                return False, None, 0, self._time, self._last
            self._repeat += 1
        else:
            inverse = bits ^ (bits >> 8)
            if (inverse >> 16) & 255 != 255 or (not self._extended and inverse & 255 != 255):
                raise ValueError("invalid NEC inverse bytes")
            self.address = bits & 0xffff
            self._last = (bits >> 16) & 255
            self._repeat = 0
        self._time = now
        if self._callback:
            self._callback(self._last)
        return True, None, self._repeat, now, self._last
