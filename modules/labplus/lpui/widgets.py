# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""Controls built from native image drawing operations."""
from .core import ACCENT, BG, INK, MINT, MUTED, PANEL, Widget, box


class Card(Widget):
    """Rounded RGB565 background with optional vertical gradient and inset shadow space."""

    def __init__(self, x, y, w, h, color=PANEL, radius=12, *, gradient=None, alpha=255, shadow=0):
        super().__init__(x, y, w, h)
        if not 0 <= alpha <= 255 or shadow < 0 or 2 * shadow >= min(w, h):
            raise ValueError("invalid alpha or shadow")
        self.color, self.radius = color, radius
        self.gradient, self.alpha, self.shadow = gradient, alpha, shadow

    def draw(self, screen):
        box(screen.frame, self.x, self.y, self.w, self.h, self.color, self.radius,
            gradient=self.gradient, alpha=self.alpha, shadow=self.shadow)


class Label(Widget):
    """Single line of native UTF-8 text. With scale > 0 use 8x10 bitmap ASCII."""

    def __init__(self, x, y, w, h, text, color=INK, align="left", scale=0):
        super().__init__(x, y, w, h)
        if align not in ("left", "center", "right") or scale not in (0, 1, 2):
            raise ValueError("invalid text alignment or scale")
        self.color, self.align, self.scale = color, align, scale
        self._text = str(text)

    @property
    def text(self):
        return self._text

    @text.setter
    def text(self, value):
        value = str(value)
        if value != self._text:
            self._text = value
            self.invalidate()

    def draw(self, screen):
        screen.text(self.x, self.y, self.w, self.h, self.text, self.color, self.align, self.scale)


class Button(Label):
    """A visible key binding. Handlers take no arguments."""

    def __init__(self, x, y, w, h, key, text, on_click=None, on_hold=None, on_repeat=None,
                 bg=ACCENT, color=BG):
        super().__init__(x, y, w, h, text, color)
        if key not in ("A", "B") or w < 54 or h < 30:
            raise ValueError("button needs A or B and at least 54x30 pixels")
        self.key, self.bg = key, bg
        self.handlers = {"click": on_click, "hold": on_hold, "repeat": on_repeat}

    def draw(self, screen):
        x, y, w, h = self.x, self.y, self.w, self.h
        box(screen.frame, x, y, w, h, self.bg, 11)
        box(screen.frame, x + 8, y + h // 2 - 12, 24, 24, self.color, 7)
        screen.text(x + 8, y, 24, h, self.key, self.bg, "center", 2)
        screen.text(x + 35, y, w - 42, h, self.text, self.color, "center")


class Icon(Widget):
    """Small vector icons on a square canvas."""

    def __init__(self, x, y, name, size=20, color=INK):
        super().__init__(x, y, size, size)
        if size < 8:
            raise ValueError("icon needs at least 8 pixels")
        self.color = color
        self._name = None
        self.name = name

    @property
    def name(self):
        return self._name

    @name.setter
    def name(self, value):
        if value not in ("play", "pause", "next", "stop", "plus", "minus", "check", "clock"):
            raise ValueError("unknown icon")
        if value != self._name:
            self._name = value
            self.invalidate()

    def draw(self, screen):
        img, c, s = screen.frame, self.color, self.w
        x, y, d = self.x, self.y, max(1, s // 6)
        cx, cy = x + s // 2, y + s // 2
        if self.name in ("play", "next"):
            right = x + s - d - 1
            img.draw_triangle(x + d, y + 1, x + d, y + s - 2, right, cy, color=c, fill=True)
            if self.name == "next":
                box(img, right, y + 1, d, s - 2, c)
        elif self.name == "pause":
            for left in (x + d, x + s - 2 * d):
                box(img, left, y + 1, d, s - 2, c)
        elif self.name == "stop":
            box(img, x + 1, y + 1, s - 2, s - 2, c, 2)
        elif self.name in ("plus", "minus"):
            box(img, x, cy - d // 2, s, d, c)
            if self.name == "plus":
                box(img, cx - d // 2, y, d, s, c)
        elif self.name == "check":
            img.draw_line(x + d, cy, cx - 1, y + s - d - 1, color=c, thickness=d)
            img.draw_line(cx - 1, y + s - d - 1, x + s - d - 1, y + d, color=c, thickness=d)
        else:
            img.draw_circle(cx, cy, s // 2 - 1, color=c, fill=True)
            img.draw_line(cx, cy, cx, y + d + 1, color=screen.page.bg, thickness=2)
            img.draw_line(cx, cy, x + s - d - 2, cy, color=screen.page.bg, thickness=2)


class ProgressBar(Widget):
    def __init__(self, x, y, w, h, value=0, minimum=0, maximum=100, color=MINT, track=PANEL):
        super().__init__(x, y, w, h)
        if minimum >= maximum:
            raise ValueError("minimum must be below maximum")
        self.minimum, self.maximum = minimum, maximum
        self.color, self.track = color, track
        self._value = minimum
        self.value = value

    @property
    def value(self):
        return self._value

    @value.setter
    def value(self, value):
        value = max(self.minimum, min(value, self.maximum))
        if value != self._value:
            self._value = value
            self.invalidate()

    def _pixels(self, width):
        return int((self.value - self.minimum) * width // (self.maximum - self.minimum))

    def draw(self, screen):
        box(screen.frame, self.x, self.y, self.w, self.h, self.track, self.h // 2)
        box(screen.frame, self.x, self.y, self._pixels(self.w), self.h, self.color, self.h // 2)


class Slider(ProgressBar):
    def __init__(self, x, y, w, h, value=0, minimum=0, maximum=100, step=5, color=ACCENT, track=PANEL):
        super().__init__(x, y, w, h, value, minimum, maximum, color, track)
        if step <= 0 or w <= h or h < 6:
            raise ValueError("slider needs positive step and width > height >= 6")
        self.step = step

    def adjust(self, steps):
        self.value += steps * self.step

    def draw(self, screen):
        r = (self.h - 1) // 2
        x, y = self.x + r, self.y + r
        width = self.w - 2 * r - 1
        offset = self._pixels(width)
        box(screen.frame, x, y - 2, width, 5, self.track, 2)
        box(screen.frame, x, y - 2, offset, 5, self.color, 2)
        screen.frame.draw_circle(x + offset, y, r, color=self.color, fill=True)


class _Toggle(Widget):
    def __init__(self, x, y, checked=False, color=MINT):
        super().__init__(x, y, self._width, 24)
        self.color, self._checked = color, bool(checked)

    @property
    def checked(self):
        return self._checked

    @checked.setter
    def checked(self, value):
        value = bool(value)
        if value != self._checked:
            self._checked = value
            self.invalidate()

    def toggle(self):
        self.checked = not self.checked


class Switch(_Toggle):
    _width = 44

    def draw(self, screen):
        img = screen.frame
        box(img, self.x, self.y, self.w, self.h, self.color if self.checked else PANEL, 12)
        x = self.x + (32 if self.checked else 12)
        img.draw_circle(x, self.y + 12, 8, color=BG if self.checked else INK, fill=True)


class CheckBox(_Toggle):
    _width = 24

    def draw(self, screen):
        x, y, img = self.x, self.y, screen.frame
        box(img, x, y, 24, 24, self.color if self.checked else MUTED, 6)
        if self.checked:
            img.draw_line(x + 5, y + 12, x + 10, y + 17, color=BG, thickness=3)
            img.draw_line(x + 10, y + 17, x + 18, y + 7, color=BG, thickness=3)
        else:
            box(img, x + 2, y + 2, 20, 20, screen.page.bg, 4)


class Badge(Label):
    def __init__(self, x, y, w, h, text, bg=PANEL, color=INK, scale=0):
        super().__init__(x, y, w, h, text, color, "center", scale)
        self.bg = bg

    def draw(self, screen):
        box(screen.frame, self.x, self.y, self.w, self.h, self.bg, self.h // 2)
        super().draw(screen)


class _Choice(Widget):
    def __init__(self, x, y, w, h, items, selected, color):
        super().__init__(x, y, w, h)
        self.items = tuple(str(item) for item in items)
        self.color, self._selected = color, 0
        self.selected = selected

    @property
    def selected(self):
        return self._selected

    @selected.setter
    def selected(self, index):
        if type(index) is not int or not 0 <= index < len(self.items):
            raise ValueError("selection must index a non-empty list")
        if index != self._selected:
            self._selected = index
            self.invalidate()

    @property
    def item(self):
        return self.items[self.selected]

    def move(self, steps):
        self.selected = (self.selected + steps) % len(self.items)


class RadioGroup(_Choice):
    """One choice per column, with equally spaced radio buttons."""

    def __init__(self, x, y, w, h, items, selected=0, color=MINT):
        super().__init__(x, y, w, h, items, selected, color)
        if w < 24 * len(self.items) or h < 18:
            raise ValueError("radio options need at least 24x18 pixels each")

    def draw(self, screen):
        img, cy = screen.frame, self.y + self.h // 2
        n = len(self.items)
        for i, text in enumerate(self.items):
            x = self.x + i * self.w // n
            right = self.x + (i + 1) * self.w // n
            active = i == self.selected
            img.draw_circle(x + 8, cy, 8, color=self.color if active else MUTED, fill=True)
            img.draw_circle(x + 8, cy, 6, color=screen.page.bg, fill=True)
            if active:
                img.draw_circle(x + 8, cy, 4, color=self.color, fill=True)
            screen.text(x + 21, self.y, right - x - 21, self.h, text, self.color if active else INK)


class Menu(_Choice):
    """Scrollable vertical choices. Show only complete rows."""

    def __init__(self, x, y, w, h, items, selected=0, row_height=32, color=MINT):
        super().__init__(x, y, w, h, items, selected, color)
        if w < 28 or type(row_height) is not int or not 8 <= row_height <= h:
            raise ValueError("menu needs width >= 28 and 8 <= row_height <= height")
        self.row_height = row_height

    def draw(self, screen):
        count, rh = len(self.items), self.row_height
        rows = min(count, self.h // rh)
        top = min(max(0, self.selected - rows // 2), count - rows)
        width = self.w
        if count > rows:
            width -= 8
            height = rows * rh
            thumb = max(4, height * rows // count)
            offset = top * (height - thumb) // (count - rows)
            box(screen.frame, self.x + width + 5, self.y, 3, height, PANEL, 1)
            box(screen.frame, self.x + width + 5, self.y + offset, 3, thumb, self.color, 1)
        for row in range(rows):
            y = self.y + row * rh
            active = top + row == self.selected
            if active:
                box(screen.frame, self.x, y, width, rh, self.color, 8)
            screen.text(self.x + 8, y, width - 16, rh, self.items[top + row], BG if active else INK)
