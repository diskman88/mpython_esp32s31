# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""Local RGB565 drawing surfaces and views of existing images."""
from .core import BG, Widget, _RegionWidget, _native_blit, box


def _rect(roi):
    x, y, w, h = roi
    if any(type(n) is not int for n in (x, y, w, h)) or w <= 0 or h <= 0:
        raise ValueError("expected an integer rectangle with positive size")
    return x, y, w, h


class Canvas(_RegionWidget):
    """Draw on image in local coordinates, then invalidate the changed area."""

    def __init__(self, x, y, w, h, bg=BG):
        super().__init__(x, y, w, h)
        self.bg, self._image = bg, None

    @property
    def image(self):
        if self._image is None:
            import image
            surface = image.Image(self.w, self.h, image.RGB565)
            box(surface, 0, 0, self.w, self.h, self.bg)
            self._image = surface
        return self._image

    def clear(self, color=None):
        box(self.image, 0, 0, self.w, self.h, self.bg if color is None else color)
        self.invalidate()

    def invalidate(self, roi=None):
        """Mark the whole canvas or a local (x, y, w, h) clipped to its bounds."""
        if roi is None:
            super().invalidate()
        else:
            self._mark(*_rect(roi))

    def draw_region(self, screen, roi):
        x, y = self.x + roi[0], self.y + roi[1]
        if _native_blit is None or not _native_blit(screen.frame, self.image, x, y, roi, 255):
            screen.frame.draw_image(self.image, x, y, roi=roi)


def _fit(mode):
    if mode not in ("contain", "cover", "stretch"):
        raise ValueError("fit must be contain, cover or stretch")
    return mode


def _source_rect(source, roi):
    width, height = source.width(), source.height()
    if width < 1 or height < 1:
        raise ValueError("empty image")
    if roi is None:
        return 0, 0, width, height
    x, y, w, h = roi
    if x < 0 or y < 0 or x + w > width or y + h > height:
        raise ValueError("crop outside source image")
    return roi


def _scale(size, source_size):
    # draw_image floors the scaled size. Avoid dropping the last row or column
    # when a fractional factor rounds just below an integer pixel count.
    scale = size / source_size
    return scale if source_size * scale >= size else (size + 0.001) / source_size


def _blit(dst, x, y, w, h, source, fit, roi, bg):
    # Crop the source for cover, or shrink the destination for contain.
    # Computing the destination bounds first keeps the draw inside the widget.
    sx, sy, sw, sh = _source_rect(source, roi)
    if fit == "cover":
        cw = min(sw, max(1, sh * w // h))
        ch = min(sh, max(1, sw * h // w))
        sx, sy = sx + (sw - cw) // 2, sy + (sh - ch) // 2
        sw, sh = cw, ch
    elif fit == "contain" and sw * h != sh * w:
        box(dst, x, y, w, h, bg)
        dw = min(w, max(1, sw * h // sh))
        dh = min(h, max(1, sh * w // sw))
        x, y = x + (w - dw) // 2, y + (h - dh) // 2
        w, h = dw, dh
    if w == sw and h == sh and _native_blit is not None and _native_blit(dst, source, x, y, (sx, sy, sw, sh), 255):
        return
    dst.draw_image(source, x, y, roi=(sx, sy, sw, sh), x_scale=_scale(w, sw), y_scale=_scale(h, sh))


class ImageView(Widget):
    """Display a retained image. Call invalidate() after editing it in place."""

    def __init__(self, x, y, w, h, image, fit="contain", roi=None, bg=BG):
        super().__init__(x, y, w, h)
        self.bg, self._fit = bg, _fit(fit)
        self._image = None
        self._roi = None if roi is None else _rect(roi)
        self.image = image

    @property
    def image(self):
        return self._image

    @image.setter
    def image(self, source):
        _source_rect(source, self._roi)
        if source is not self._image:
            self._image = source
            self.invalidate()

    @property
    def fit(self):
        return self._fit

    @fit.setter
    def fit(self, mode):
        if mode != self._fit:
            self._fit = _fit(mode)
            self.invalidate()

    @property
    def roi(self):
        return self._roi

    @roi.setter
    def roi(self, value):
        rect = None if value is None else _rect(value)
        _source_rect(self.image, rect)
        if rect != self._roi:
            self._roi = rect
            self.invalidate()

    def draw(self, screen):
        _blit(screen.frame, self.x, self.y, self.w, self.h, self.image, self.fit, self.roi, self.bg)
