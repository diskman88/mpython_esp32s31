# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Ledong MAX S31 · 480 x 854. Touch the bottom button to toggle WS2812."""
import time
import lvgl as lv
import lvgl_port
import mpython as board
from machine import Pin
from neopixel import NeoPixel

RGB_GPIO = 42
RGB_COUNT = 1
RGB_COLOR = (0, 36, 25)
OFF = (0, 0, 0)
BG, PANEL, INK, MUTED = 0x091320, 0x142336, 0xF3F8FF, 0xA5B8CF
MINT, GOLD, BLUE = 0x52E4BE, 0xFFBB69, 0x80B9FF


def paint(obj, color):
    obj.set_style_bg_color(lv.color_hex(color), 0)


def box(parent, x, y, w, h, color, radius=20, button=False):
    item = lv.button(parent) if button else lv.obj(parent)
    item.set_size(w, h)
    item.set_pos(x, y)
    item.set_style_pad_all(0, 0)
    item.set_style_border_width(0, 0)
    item.set_style_shadow_width(0, 0)
    item.set_style_radius(radius, 0)
    item.set_style_bg_opa(255, 0)
    item.remove_flag(lv.obj.FLAG.SCROLLABLE)
    if not button:
        item.remove_flag(lv.obj.FLAG.CLICKABLE)
    paint(item, color)
    return item


def label(parent, x, y, text, color=INK, scale=256):
    item = lv.label(parent)
    item.set_text(text)
    item.set_pos(x, y)
    item.set_style_text_color(lv.color_hex(color), 0)
    if scale != 256:
        item.set_style_transform_pivot_x(0, 0)
        item.set_style_transform_pivot_y(0, 0)
        item.set_style_transform_scale(scale, 0)
    return item


class Dashboard:
    def __init__(self, pixels):
        self.pixels = pixels
        self.on = False
        self.changed = False
        self.failed = set()
        self.history = []
        root = lv.screen_active()
        root.remove_flag(lv.obj.FLAG.SCROLLABLE)
        paint(root, BG)
        box(root, 22, 26, 6, 34, MINT, 3)
        label(root, 42, 20, "传感器看板", INK, 364)
        self.battery = label(root, 314, 30, "电池  -- V", MUTED)
        lux = box(root, 18, 86, 444, 198, 0x103730)
        label(lux, 22, 16, "光照度  /  lx", MINT)
        label(lux, 280, 16, "近 20 秒", MUTED)
        self.lux = label(lux, 20, 48, "--", INK, 500)
        self.bars = [box(lux, 23 + i * 10, 175, 6, 3, 0x286052, 3)
                     for i in range(40)]
        self.env = []
        for i, (title, color) in enumerate((("温度  /  °C", GOLD), ("气压  /  hPa", BLUE))):
            tile = box(root, 18 + 228 * i, 298, 216, 120, PANEL)
            label(tile, 18, 16, title, color)
            self.env.append(label(tile, 18, 53, "--", INK, 388))
        motion = box(root, 18, 432, 444, 262, PANEL)
        label(motion, 20, 17, "运动与磁场")
        label(motion, 226, 17, "加速度 g", MINT)
        label(motion, 335, 17, "角速度", BLUE)
        self.axes = []
        for i, axis in enumerate("XYZ"):
            x = 18 + 141 * i
            label(motion, x, 60, axis, MUTED)
            self.axes.append((label(motion, x, 94, "--", MINT),
                              label(motion, x, 128, "--", BLUE)))
        box(motion, 18, 169, 408, 1, 0x304359, 0)
        self.field = label(motion, 18, 190, "磁场  -- uT")
        label(motion, 18, 224, "角速度单位  °/s", MUTED)
        self.button = box(root, 18, 712, 444, 116, 0x253B51, 24, True)
        label(self.button, 24, 18, "RGB 灯    GPIO42", INK)
        self.hint = label(self.button, 24, 60, "已关闭  ·  点击开启", MUTED)
        self.track = box(self.button, 320, 31, 98, 54, 0x51677F, 27)
        self.knob = box(self.track, 6, 6, 42, 42, INK, 21)
        self.button.add_event_cb(self.clicked, lv.EVENT.CLICKED, None)

    def clicked(self, event):
        # Keep device I/O out of the LVGL callback.
        self.changed = not self.changed

    def apply_switch(self):
        if not self.changed:
            return
        self.changed = False
        try:
            self.pixels.fill(OFF if self.on else RGB_COLOR)
            self.pixels.write()
        except OSError as error:
            self.hint.set_text("写入失败  ·  点击重试")
            print("RGB:", error)
            return
        self.on = not self.on
        self.knob.set_x(50 if self.on else 6)
        paint(self.track, MINT if self.on else 0x51677F)
        paint(self.button, 0x10534A if self.on else 0x253B51)
        self.hint.set_text("已开启  ·  点击关闭" if self.on else "已关闭  ·  点击开启")

    def sample(self, name, read):
        try:
            result = read()
            self.failed.discard(name)
            return result
        except (OSError, RuntimeError, ValueError) as error:
            if name not in self.failed:
                self.failed.add(name)
                print(name, error)
            return None

    def environment(self):
        lux = self.sample("light", board.light.read)
        self.lux.set_text("--" if lux is None else "%.1f" % lux)
        self.history.append(lux)
        if len(self.history) > 40:
            self.history.pop(0)
        peak = max([1] + [v for v in self.history if v is not None])
        for i, v in enumerate(self.history):
            bar = self.bars[40 - len(self.history) + i]
            h = 3 if v is None else max(3, int(62 * v / peak))
            bar.set_y(178 - h)
            bar.set_height(h)
            paint(bar, 0x286052 if v is None else MINT)
        air = self.sample("pressure", board.barometer.read)
        self.env[0].set_text("%.1f" % air[0] if air else "--")
        self.env[1].set_text("%.1f" % (air[1] / 100) if air else "--")
        mag = self.sample("magnetometer", board.magnetometer.read)
        self.field.set_text("磁场  %.1f uT" % sum(v*v for v in mag)**0.5 if mag else "磁场  -- uT")
        mv = self.sample("battery", board.battery.voltage)
        self.battery.set_text("电池  %.2f V" % (mv / 1000) if mv else "电池  -- V")

    def motion(self):
        values = self.sample("imu", board.imu.read)
        for i, (acc, gyro) in enumerate(self.axes):
            acc.set_text("%+.2f" % (values[i] / 9.80665) if values else "--")
            gyro.set_text("%+.1f" % values[i+3] if values else "--")


def run():
    pixels = NeoPixel(Pin(RGB_GPIO, Pin.OUT), RGB_COUNT)
    pixels.fill(OFF)
    pixels.write()
    lvgl_port.init()
    try:
        ui = Dashboard(pixels)
        slow = fast = time.ticks_ms()
        while True:
            ui.apply_switch()
            now = time.ticks_ms()
            if time.ticks_diff(now, slow) >= 0:
                ui.environment()
                slow = time.ticks_add(now, 500)
            if time.ticks_diff(now, fast) >= 0:
                ui.motion()
                fast = time.ticks_add(now, 200)
            time.sleep_ms(20)
    finally:
        try:
            pixels.fill(OFF)
            pixels.write()
        finally:
            try:
                lvgl_port.deinit()
            finally:
                board.deinit()


if __name__ == "__main__":
    run()
