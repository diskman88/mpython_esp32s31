# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0
"""Cooperative timers, numeric tweens and image sequences, measured in milliseconds."""


class Timer:
    """Schedule with page.schedule(). Slow updates skip missed periods."""

    def __init__(self, interval_ms, callback, *, repeat=True):
        if type(interval_ms) is not int or interval_ms <= 0 or not callable(callback):
            raise ValueError("expected a positive interval and a callback")
        self.interval = interval_ms
        self.callback = callback
        self.repeat = repeat
        self.restart()

    def restart(self):
        self.elapsed = 0
        self.finished = self.paused = False

    def pause(self):
        self.paused = True

    def resume(self):
        self.paused = False

    def advance(self, delta_ms):
        if self.paused or self.finished:
            return
        self.elapsed += delta_ms
        if self.elapsed >= self.interval:
            self.elapsed %= self.interval
            self.finished = not self.repeat
            self.callback()


class Animation(Timer):
    """Interpolate an integer property. Only deliver values that changed."""

    def __init__(self, start, end, duration_ms, callback, *, repeat=False):
        if type(start) is not int or type(end) is not int:
            raise ValueError("animation endpoints must be integers")
        self.start, self.end = start, end
        self._frames = None
        super().__init__(duration_ms, callback, repeat=repeat)

    @classmethod
    def frames(cls, images, interval_ms, callback, *, repeat=True):
        """Present an existing sequence of images, skipping late frames."""
        frames = tuple(images)
        if not frames or type(interval_ms) is not int or interval_ms <= 0:
            raise ValueError("expected frames and a positive frame interval")
        animation = cls(0, len(frames), len(frames) * interval_ms, callback, repeat=repeat)
        animation._frames = frames
        return animation

    def restart(self):
        super().restart()
        self._previous = None

    def advance(self, delta_ms):
        if self.paused or self.finished:
            return
        self.elapsed += delta_ms
        if self.repeat:
            self.elapsed %= self.interval
        elif self.elapsed >= self.interval:
            self.elapsed = self.interval
            self.finished = True
        distance = abs(self.end - self.start) * self.elapsed // self.interval
        value = self.start + (distance if self.end >= self.start else -distance)
        if self._frames is not None:
            value = min(value, len(self._frames) - 1)
        if value != self._previous:
            self._previous = value
            self.callback(value if self._frames is None else self._frames[value])
