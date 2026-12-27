# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""Bounded time series."""
from .core import MINT, Widget, box


class Sparkline(Widget):
    """Plot the most recent samples over their current range."""

    def __init__(self, x, y, w, h, values=(), capacity=32, color=MINT):
        super().__init__(x, y, w, h)
        if type(capacity) is not int or capacity < 1:
            raise ValueError("capacity must be a positive integer")
        self.capacity, self.color = capacity, color
        self.set_values(values)

    def set_values(self, values):
        self._values = []
        for value in values:
            self.push(value)
        self.invalidate()

    def push(self, value):
        if len(self._values) == self.capacity:
            self._values.pop(0)
        self._values.append(value)
        self.invalidate()

    def draw(self, screen):
        data = self._values
        if not data:
            return
        if len(data) == 1:
            box(screen.frame, self.x + self.w // 2, self.y + self.h // 2, 1, 1, self.color)
            return
        low, high = min(data), max(data)
        for i, value in enumerate(data):
            x = self.x + i * (self.w - 1) // (len(data) - 1)
            y = self.y + self.h // 2
            if high != low:
                y = self.y + int((high - value) * (self.h - 1) / (high - low))
            if i:
                screen.frame.draw_line(last_x, last_y, x, y, color=self.color)
            last_x, last_y = x, y
