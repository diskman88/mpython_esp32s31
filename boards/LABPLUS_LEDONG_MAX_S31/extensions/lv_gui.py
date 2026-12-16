# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Immediate-mode CANVAS for the S31 framebuffer and optional native LVGL widgets."""
import mpython
from gui import UI


def _rgb565(rgb):
    return (rgb >> 8 & 0xf800) | (rgb >> 5 & 0x7e0) | (rgb >> 3 & 31)


class CANVAS:
    def __init__(self, scr=None):
        self.screen = mpython.screen if scr is None else scr
        self._ui = UI(self.screen)
        self._background = 0

    def set_bg_color(self, color):
        self._background = _rgb565(color)

    def clear(self, x=0, y=0, width=None, heght=None, row=None):
        if row is not None:
            y, heght = row * 24, 24
        self.screen.fill_rect(x, y, width or self.screen.lcd_width, heght or self.screen.lcd_height,
                              self._background)

    def draw_label(self, text, x=10, y=10, row=None, color=0xffffff, wrap=False):
        self.screen.DispChar(str(text), x, y if row is None else row * 24, _rgb565(color), wrap)

    def draw_progress_bar(self, x=10, y=10, width=200, height=20, progress=20, border_color=0xffffff):
        self._ui.ProgressBar(x, y, width, height, progress, _rgb565(border_color))

    def draw_qrcode(self, x=10, y=10, scale=4, _str=""):
        return self._ui.qr_code(_str, x, y, scale)

    def update(self):
        self.screen.show()


class LV_GUI:
    def __init__(self, scr=None):
        import lvgl as lv
        import lvgl_port
        self._port = lvgl_port if scr is None else None
        if self._port:
            self._port.init()
        try:
            self.scr = lv.screen_active() if scr is None else scr
        except Exception:
            self.deinit()
            raise

    def deinit(self):
        if self._port:
            self._port.deinit()
            self._port = None
        self.scr = None


class GUI_Widget:
    def __init__(self, scr=None):
        import lvgl as lv
        self._lv = lv
        self.scr = lv.screen_active() if scr is None else scr
        self._items = {}

    def _create(self, key, factory, x, y, width, height):
        if key in self._items:
            raise ValueError("duplicate widget key")
        item = factory(self.scr)
        item.set_size(width, height)
        item.set_pos(x, y)
        self._items[key] = item
        return item

    def label_init(self, txt="label 1", x=10, y=10, width=300, height=24, key="label"):
        label = self._create(key, self._lv.label, x, y, width, height)
        label.set_text(str(txt))
        return label

    def label_set_txt(self, txt, key="label"):
        self._items[key].set_text(str(txt))

    def bar_init(self, x=10, y=10, width=60, height=34, key="bar"):
        return self._create(key, self._lv.bar, x, y, width, height)

    def bar_set_range(self, minimum, maximum, key="bar"):
        self._items[key].set_range(minimum, maximum)

    def bar_set_value(self, value=0, anim=False, key="bar"):
        self._items[key].set_value(value, int(anim))
