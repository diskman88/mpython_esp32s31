# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0
"""Retained UI for RGB565 displays with optional input."""

import time

BG = (15, 18, 36)
PANEL = (42, 47, 76)
INK = (255, 247, 228)
MUTED = (174, 182, 211)
ACCENT = (255, 148, 105)
MINT = (106, 226, 188)
_MAX_REGIONS = 16


def _add_region(regions, x, y, w, h):
    # A seventeenth rectangle requests a full write. Stop recording after that.
    if regions is None or len(regions) > _MAX_REGIONS:
        return
    i = 0
    while i < len(regions):
        a, b, c, d = regions[i]
        if x <= a + c + 1 and a <= x + w + 1 and y <= b + d + 1 and b <= y + h + 1:
            left, top = min(x, a), min(y, b)
            width = max(x + w, a + c) - left
            height = max(y + h, b + d) - top
            # Trade at most 64 extra RGB565 pixels for one fewer LCD window.
            if width * height <= w * h + c * d + 64:
                x, y, w, h = left, top, width, height
                regions.pop(i)
                i = 0
                continue
        i += 1
    regions.append((x, y, w, h))


try:
    from _lpui import add_region as _native_region, box as _native_box, blit as _native_blit
except ImportError:
    _native_box = _native_blit = None
else:
    _add_region = _native_region


def box(img, x, y, w, h, color, radius=0, *, gradient=None, alpha=255, shadow=0):
    """Draw a filled box, including narrow or empty progress fills."""
    if w <= 0 or h <= 0:
        return
    radius = min(radius, w // 2, h // 2)
    if _native_box is not None and x >= 0 and y >= 0:
        _native_box(img, x, y, w, h, color, max(0, radius), gradient, alpha, shadow)
        return
    if gradient is not None or alpha != 255 or shadow:
        raise ValueError("effects require native LPUI and nonnegative coordinates")
    if radius > 0:
        img.draw_rounded_rectangle(x, y, w, h, radius, color=color, fill=True)
    else:
        img.draw_rectangle(x, y, w, h, color=color, fill=True)


class Keys:
    """Poll two is_pressed() inputs. Times are in milliseconds."""

    def __init__(self, a, b, debounce=25, hold=550, repeat=160):
        self.a, self.b = a, b
        self.debounce, self.hold, self.repeat = debounce, hold, repeat
        self._raw = self._down = None
        self._blocked = self._long = False
        self._changed = self._since = 0

    def poll(self):
        now = time.ticks_ms()
        a, b = self.a.is_pressed(), self.b.is_pressed()
        raw = "A" if a else "B" if b else None
        if raw != self._raw:
            self._raw, self._changed = raw, now
        if a and b or (raw and self._down and raw != self._down):
            self._blocked = True
        if self._blocked:
            if not raw and time.ticks_diff(now, self._changed) >= self.debounce:
                self._blocked = False
                self._down = None
            return None
        if self._down != raw:
            if time.ticks_diff(now, self._changed) < self.debounce:
                return None
            previous, self._down = self._down, raw
            if raw:
                self._since, self._long = now, False
            elif not self._long:
                return previous, "click"
        elif raw and time.ticks_diff(now, self._since) >= (self.repeat if self._long else self.hold):
            event = "repeat" if self._long else "hold"
            self._since, self._long = now, True
            return raw, event
        return None


class Widget:
    """Fixed bounds. Custom widgets draw inside them and invalidate after changes."""

    _layer = None
    _overlap = False

    def __init__(self, x, y, w, h):
        if any(type(v) is not int for v in (x, y, w, h)) or min(x, y) < 0 or min(w, h) <= 0:
            raise ValueError("invalid widget bounds")
        self.x, self.y, self.w, self.h = x, y, w, h
        self._dirty = self._visible = True

    def invalidate(self):
        self._dirty = True

    @property
    def visible(self):
        return self._visible

    @visible.setter
    def visible(self, value):
        if value != self._visible:
            self._visible = value
            self.invalidate()

    def draw(self, screen):
        raise NotImplementedError

    def _damage(self, regions):
        _add_region(regions, self.x, self.y, self.w, self.h)

    def _draw_changes(self, screen, regions):
        box(screen.frame, self.x, self.y, self.w, self.h, screen.page.bg)
        if self.visible:
            self.draw(screen)
        self._damage(regions)


class _RegionWidget(Widget):
    """Opaque viewport. Subclasses paint every pixel of each local rectangle."""

    def _mark(self, x, y, w, h):
        if self._dirty is True or not self.visible:
            return
        right, bottom = min(x + w, self.w), min(y + h, self.h)
        x, y = max(0, x), max(0, y)
        if right > x and bottom > y:
            if not self._dirty:
                self._dirty = []
            _add_region(self._dirty, x, y, right - x, bottom - y)
            if len(self._dirty) > _MAX_REGIONS:
                self.invalidate()

    def _damage(self, regions):
        if self._dirty is True:
            super()._damage(regions)
        elif self._dirty:
            for x, y, w, h in self._dirty:
                _add_region(regions, self.x + x, self.y + y, w, h)

    def _draw_changes(self, screen, regions):
        if not self.visible:
            super()._draw_changes(screen, regions)
            return
        if self._dirty is True:
            self.draw(screen)
        else:
            for roi in self._dirty:
                self.draw_region(screen, roi)
        self._damage(regions)

    def draw(self, screen):
        self.draw_region(screen, (0, 0, self.w, self.h))


class Layer:
    """Group widgets in a fixed paint order, without allocating another framebuffer."""

    def __init__(self, page):
        self._page = page
        self._visible = True
        self._order = page._next_layer
        page._next_layer += 1

    def add(self, widget):
        return self._page._add(widget, self)

    @property
    def visible(self):
        return self._visible

    @visible.setter
    def visible(self, value):
        if self._visible != bool(value):
            self._visible = bool(value)
            for widget in self._page._widgets:
                if widget._layer is self and widget.visible:
                    widget.invalidate()


class Page:
    """Paint bottom to top, in insertion order within each layer."""

    def __init__(self, bg=BG):
        self.bg = bg
        self._widgets = []
        self._buttons = {}
        self._next_layer = 0
        self._base = Layer(self)
        self._tickers = []
        self._tasks = ()

    def layer(self):
        return Layer(self)

    def add(self, widget):
        return self._add(widget, self._base)

    def _add(self, widget, layer):
        from .widgets import Button
        if widget._layer is not None:
            raise ValueError("widget already belongs to a page")
        if isinstance(widget, Button):
            if widget.key in self._buttons:
                raise ValueError("key already assigned")
            self._buttons[widget.key] = widget
        index = 0
        for other in self._widgets:
            if other._layer._order <= layer._order:
                index += 1
            if (widget.x < other.x + other.w and other.x < widget.x + widget.w
                    and widget.y < other.y + other.h and other.y < widget.y + widget.h):
                other._overlap = widget._overlap = True
        widget._layer = layer
        widget.invalidate()
        self._widgets.insert(index, widget)
        if hasattr(widget, "tick"):
            self._tickers.append(widget)
        return widget

    def schedule(self, task):
        """Run a timer or animation during updates of this page."""
        if task in self._tasks or task.finished:
            raise ValueError("task already scheduled or finished")
        self._tasks += (task,)
        return task

    def unschedule(self, task):
        self._tasks = tuple(item for item in self._tasks if item is not task)

    def dispatch(self, key, event):
        button = self._buttons.get(key)
        if button and button.visible and button._layer.visible:
            handler = button.handlers.get(event)
            if handler:
                handler()


class Screen:
    """One RGB565 canvas for all pages. A supplied LCD remains caller-owned."""

    def __init__(self, lcd=None, *, keys=None, backlight=70):
        import image
        self.keys, self.page = keys, None
        self._owned = lcd is None
        self._shared = False
        self.frame = self._strip = None
        if self._owned:
            import display
            if display.owner() is not None:
                raise RuntimeError("LCD already in use, pass the existing display or release it first")
            if hasattr(display, "_open_ui"):
                lcd, self.frame = display._open_ui(backlight)
                self._shared = True
            else:
                lcd = display.Display(backlight=backlight)
        self.lcd = lcd
        try:
            self.width, self.height = lcd.width(), lcd.height()
            if not self._shared:
                self.frame = image.Image(self.width, self.height, image.RGB565)
        except BaseException:
            self.deinit()
            raise

    def deinit(self):
        lcd, self.lcd = self.lcd, None
        self.frame = self._strip = self.page = None
        if self._owned and lcd is not None:
            lcd.deinit()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.deinit()

    def grid(self, cols, rows, col, row, *, colspan=1, rowspan=1, margin=0, gap=0):
        """Return (x, y, w, h) for a zero-based cell or span in screen pixels."""
        if (col < 0 or row < 0 or colspan < 1 or rowspan < 1 or col + colspan > cols
                or row + rowspan > rows or gap < 0 or margin < 0):
            raise ValueError("invalid grid cell")
        w = self.width - 2 * margin + gap
        h = self.height - 2 * margin + gap
        if w < cols * (gap + 1) or h < rows * (gap + 1):
            raise ValueError("grid too small")
        x, y = w * col // cols, h * row // rows
        return (margin + x, margin + y, w * (col + colspan) // cols - x - gap,
                h * (row + rowspan) // rows - y - gap)

    def show(self, page):
        self.page, self._full, self._last = page, True, None

    def text(self, x, y, w, h, text, color=INK, align="left", scale=0):
        """Clip a single line to its rectangle using one reusable text strip."""
        if not text:
            return
        if self._strip is None:
            import image
            self._strip = image.Image(self.width, 28, image.RGB565)
        strip = self._strip
        text = text.replace("\n", " ").replace("\r", " ")
        y += max(0, h - 28) // 2
        h = min(h, 28)
        strip.draw_image(self.frame, 0, 0, roi=(x, y, w, h))
        left = 0
        if align != "left":
            # The built-in proportional font does not expose glyph advances.
            width = len(text) * 8 * scale if scale else sum(11 if ord(c) < 128 else 20 for c in text)
            left = max(0, w - width)
            if align == "center":
                left //= 2
        if scale:
            strip.draw_string(left, h // 2 - 5 * scale, text, scale=scale, color=color)
        else:
            strip.draw_string_utf8(left, h // 2 - 18, text, color=color)
        self.frame.draw_image(strip, x, y, roi=(0, 0, w, h))

    def _tick(self, page, now):
        # A page switch suspends its timers. Never replay a backlog of callbacks.
        elapsed = 0 if self._last is None else max(0, time.ticks_diff(now, self._last))
        self._last = now
        for task in page._tasks:
            if task in page._tasks:
                task.advance(elapsed)
                if task.finished:
                    page.unschedule(task)
                if self.page is not page:
                    return
        for widget in page._tickers:
            if widget.visible and widget._layer.visible:
                widget.tick(now)
                if self.page is not page:
                    return

    def _composite(self, rect):
        # Expand the paint area only for widgets that cannot draw a clipped
        # rectangle. The LCD still receives only the original changed pixels.
        x, y, w, h = rect
        right, bottom = x + w, y + h
        widgets = self.page._widgets
        while True:
            expanded = False
            for item in widgets:
                if not item.visible or not item._layer.visible or hasattr(item, "draw_region"):
                    continue
                r, b = item.x + item.w, item.y + item.h
                if item.x < right and item.y < bottom and r > x and b > y:
                    if item.x < x or item.y < y or r > right or b > bottom:
                        x, y = min(x, item.x), min(y, item.y)
                        right, bottom = max(right, r), max(bottom, b)
                        expanded = True
            if not expanded:
                break
        # An opaque camera/canvas/game surface can replace all pixels in the
        # damaged window. Skip both the background fill and covered layers.
        first = 0
        for i in range(len(widgets) - 1, -1, -1):
            item = widgets[i]
            if (isinstance(item, _RegionWidget) and item.visible and item._layer.visible
                    and item.x <= x and item.y <= y and item.x + item.w >= right and item.y + item.h >= bottom):
                first = i
                break
        else:
            box(self.frame, x, y, right - x, bottom - y, self.page.bg)
        for i in range(first, len(widgets)):
            item = widgets[i]
            if not item.visible or not item._layer.visible:
                continue
            a, b = max(x, item.x), max(y, item.y)
            w, h = min(right, item.x + item.w) - a, min(bottom, item.y + item.h) - b
            if w > 0 and h > 0:
                if hasattr(item, "draw_region"):
                    item.draw_region(self, (a - item.x, b - item.y, w, h))
                else:
                    item.draw(self)

    def _paint(self, page):
        regions = []
        layered = []
        if not self._full:
            for widget in page._widgets:
                if not widget._dirty:
                    continue
                if widget._overlap:
                    widget._damage(layered)
                elif not widget._layer.visible:
                    box(self.frame, widget.x, widget.y, widget.w, widget.h, page.bg)
                    _add_region(regions, widget.x, widget.y, widget.w, widget.h)
                else:
                    widget._draw_changes(self, regions)
            if len(layered) <= _MAX_REGIONS:
                for rect in layered:
                    self._composite(rect)
                    _add_region(regions, *rect)
                return regions
        # A capped damage list may omit later changes. Repaint everything.
        box(self.frame, 0, 0, self.width, self.height, page.bg)
        for widget in page._widgets:
            if widget.visible and widget._layer.visible:
                widget.draw(self)
        return None

    def update(self, now=None):
        """Poll once, render changes, and return whether the LCD was updated."""
        if self.lcd is None:
            raise RuntimeError("screen closed")
        if self.page is None:
            return False
        if self.keys is not None:
            event = self.keys.poll()
            if event:
                self.page.dispatch(*event)
        page = self.page
        if page._tasks or page._tickers:
            self._tick(page, time.ticks_ms() if now is None else now)
            page = self.page
        changed = self._full
        for widget in page._widgets:
            if self._full or widget._dirty:
                changed = True
                if widget.x + widget.w > self.width or widget.y + widget.h > self.height:
                    raise ValueError("widget outside screen")
        if not changed:
            return False
        # Retain all dirty flags until the entire transfer succeeds.
        try:
            if self._shared:
                self.lcd._begin_paint()
            regions = self._paint(page)
            if (regions and hasattr(self.lcd, "update") and len(regions) <= _MAX_REGIONS
                    and 4 * sum(w * h for x, y, w, h in regions) < 3 * self.width * self.height):
                self.lcd.update(self.frame, regions=regions)
            else:
                self.lcd.write(self.frame, fit=False)
        except BaseException:
            # A failed transfer may invalidate the driver's previous frame.
            self._full = True
            raise
        self._full = False
        for widget in page._widgets:
            widget._dirty = False
        return True
