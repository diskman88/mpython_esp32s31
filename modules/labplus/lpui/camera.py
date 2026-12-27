# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""A preview that borrows each camera frame only for the duration of tick()."""
import time

from .core import BG
from .graphics import Canvas, _blit, _fit, _rect


class CameraView(Canvas):
    """Poll a caller-owned RGB565 provider such as sensor.snapshot every interval ms."""

    def __init__(self, x, y, w, h, provider, interval=100, fit="contain", roi=None, bg=BG):
        super().__init__(x, y, w, h, bg)
        if not callable(provider) or type(interval) is not int or interval < 1:
            raise ValueError("expected a frame provider and a positive interval in ms")
        self.provider, self.interval = provider, interval
        self.fit = _fit(fit)
        self.roi = None if roi is None else _rect(roi)
        self.paused, self.frames, self._last = False, 0, None

    def pause(self):
        """Freeze the last displayed frame without changing the sensor's power state."""
        self.paused = True

    def resume(self):
        self.paused, self._last = False, None

    def tick(self, now):
        if self.paused or (self._last is not None and time.ticks_diff(now, self._last) < self.interval):
            return
        import image
        frame = self.provider()
        if frame.format() != image.RGB565:
            raise ValueError("camera provider must return an RGB565 image")
        # A new snapshot or sensor reconfiguration can invalidate the borrowed pixels.
        _blit(self.image, 0, 0, self.w, self.h, frame, self.fit, self.roi, self.bg)
        self.frames += 1
        self._last = now
        self.invalidate()
