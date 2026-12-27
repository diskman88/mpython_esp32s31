# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0
"""Z20 • Copy MP3s to /flash/music, then run this file.

Tap A to play or pause, B to advance. Hold A/B for volume down/up.
Press A+B for the playlist. In the list, A plays, B moves and hold A returns.
On touch displays use the playlist button, track rows and volume controls.
The player starts silently and needs neither Wi-Fi nor separate artwork.
"""

import os
import time

import audio
import image
import lpui as ui
from lpui import box

MUSIC = "/flash/music/"


def duration_ms(path):
    """Use the Xing frame count if available, otherwise estimate from bitrate."""
    try:
        with open(path, "rb") as stream:
            h = stream.read(10)
            skip = 0
            if len(h) == 10 and h[:3] == b"ID3":
                skip = 10 + (h[6] << 21) + (h[7] << 14) + (h[8] << 7) + h[9]
                stream.seek(skip)
                h = stream.read(128)
            else:
                h += stream.read(118)
        if len(h) < 4 or h[0] != 255 or h[1] & 0xe6 != 0xe2:
            return 0
        version, rate = (h[1] >> 3) & 3, (h[2] >> 2) & 3
        if version == 1 or rate == 3:
            return 0
        hz = (44100, 48000, 32000)[rate] // (4, 0, 2, 1)[version]
        pos = max(h.find(b"Xing"), h.find(b"Info"))
        if 0 < pos <= len(h) - 12 and h[pos + 7] & 1:
            frames = int.from_bytes(h[pos + 8:pos + 12], "big")
            return frames * (1152 if version == 3 else 576) * 1000 // hz
        rates = (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 0)
        if version != 3:
            rates = (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160, 0)
        kbps = rates[h[2] >> 4]
        if kbps:
            return (os.stat(path)[6] - skip) * 8 // kbps
    except OSError:
        pass
    return 0


def library():
    try:
        names = sorted(os.listdir(MUSIC))
    except OSError:
        return []
    return [(name[:-4].replace("_", " "), MUSIC + name, duration_ms(MUSIC + name))
            for name in names if not name.startswith(".") and name.lower().endswith(".mp3")]


class Player:
    def __init__(self):
        self.tracks = library()
        self.index = self.elapsed = 0
        self.volume = 50
        self.state = "ready"
        self.opened = False

    def close(self):
        if self.opened:
            try:
                audio.stop()
            finally:
                audio.player_deinit()
                self.opened = False

    def fail(self, error):
        print("MP3", error)
        self.state = "error"
        self.close()

    def start(self):
        audio.player_init()
        self.opened = True
        audio.set_volume(self.volume)
        audio.play(self.tracks[self.index][1])
        self.tick = time.ticks_ms()
        self.elapsed = 0
        self.state = "starting"

    def select(self, index, play=True):
        try:
            self.close()
            self.index = index
            self.state = "ready"
            self.elapsed = 0
            if play:
                self.start()
        except (OSError, ValueError, RuntimeError) as error:
            self.fail(error)

    def press(self, key, long_press):
        try:
            if long_press:
                self.volume = max(0, min(100, self.volume + (-5 if key == "A" else 5)))
                if self.opened:
                    audio.set_volume(self.volume)
            elif not self.tracks:
                self.tracks = library()
            elif key == "B":
                playing = self.state in ("starting", "playing")
                self.select((self.index + 1) % len(self.tracks), playing)
            elif self.state == "playing":
                audio.pause()
            elif self.state == "paused":
                audio.resume()
            elif self.state != "starting":
                self.start()
        except (OSError, ValueError, RuntimeError) as error:
            self.fail(error)

    def poll(self):
        if not self.opened:
            return
        try:
            status = audio.player_status()
            now = time.ticks_ms()
            if self.state == "playing":
                self.elapsed += time.ticks_diff(now, self.tick)
            if status == 0:
                if time.ticks_diff(now, self.tick) > 5000:
                    self.fail("start timeout")
                return
            self.tick = now
            if status == 1:
                self.state = "playing"
            elif status == 2:
                self.state = "paused"
            elif status in (3, 4):
                self.state = "ended" if status == 4 else "ready"
                self.elapsed = (self.tracks[self.index][2] or self.elapsed) if status == 4 else 0
                self.close()
            else:
                self.fail(status)
        except (OSError, ValueError, RuntimeError) as error:
            self.fail(error)


BG = (16, 15, 33)
PANEL = (42, 38, 67)
WHITE = (255, 249, 239)
LILAC = (192, 169, 255)
PEACH = (255, 167, 116)
PINK = (255, 108, 133)
DIM = (166, 158, 195)


def mix(a, b, i, n):
    return tuple(a[k] + (b[k] - a[k]) * i // n for k in range(3))


def cover(art, theme):
    # Draw once per track into the same small sleeve, including clipped edges.
    sky, dusk, water, sun = (
        ((82, 50, 151), (255, 107, 118), (255, 181, 95), (255, 244, 168)),
        ((19, 18, 77), (81, 62, 180), (236, 141, 252), (255, 189, 175)),
        ((18, 80, 140), (48, 181, 193), (250, 215, 141), (255, 254, 196)),
    )[theme]
    for y in range(112):
        if y < 35:
            color = mix(sky, dusk, y, 35)
        elif y < 70:
            color = mix(dusk, water, y - 35, 35)
        else:
            color = mix(water, sky, y - 70, 42)
        box(art, 0, y, 112, 1, color)

    for x, y in ((7, 29), (13, 11), (24, 17), (38, 5), (47, 25), (58, 10),
                 (66, 17), (94, 8), (102, 22), (85, 36)):
        box(art, x, y, 1, 1, WHITE)
        if x in (24, 58, 102):
            box(art, x - 2, y, 5, 1, WHITE)
            box(art, x, y - 2, 1, 5, WHITE)

    if theme == 1:
        art.draw_circle(58, 32, 19, color=sun, fill=True)
        art.draw_ellipse(58, 32, 33, 6, -22, color=WHITE, thickness=2)
    else:
        art.draw_circle(39, 48, 17, color=sun, fill=True)
        for x, y, w in ((0, 36, 20), (12, 34, 15), (7, 44, 24), (0, 46, 20),
                        (44, 52, 24), (18, 56, 18), (92, 42, 20), (85, 44, 15)):
            box(art, x, y, w, 2, water)
        # A four-panel kite and a bowed string.
        art.draw_line(55, 57, 71, 46, color=WHITE)
        art.draw_line(71, 46, 76, 34, color=WHITE)
        for x, y in ((67, 49), (73, 42)):
            box(art, x - 2, y - 1, 5, 2, sun)
        points = ((85, 11), (91, 25), (76, 35), (69, 18))
        for i, color in enumerate((WHITE, (201, 34, 91), sun, (255, 64, 79))):
            a, b = points[i], points[(i + 1) % 4]
            art.draw_triangle(80, 22, a[0], a[1], b[0], b[1], color=color, fill=True)

    # Mountain silhouettes and broken reflections.
    for ridge, color in (
        ((51, 58, 63, 59, 64, 54, 48, 56, 45), mix(sky, dusk, 1, 2)),
        ((51, 55, 64, 68, 63, 60, 55, 59, 52), sky),
        ((58, 63, 68, 70, 68, 65, 61, 62, 58), (45, 32, 91)),
    ):
        for x in range(112):
            i = x // 14
            y = ridge[i] + (ridge[i + 1] - ridge[i]) * (x % 14) // 14 + x * 7 % 3
            art.draw_line(x, y, x, 71, color=color)
    for i in range(44):
        y = 72 + i * 29 % 40
        box(art, (i * 43) % 108, y, i % 12 + 2, 1, (dusk, sky, water)[i % 3])
    for i in range(18):
        width = 2 + (19 - i) * (i % 3 + 1) // 4
        box(art, (58 if theme == 1 else 39) - width // 2 + i * 7 % 5 - 2,
            73 + 2 * i, width, 1, sun if i < 10 else water)

    for x, base, height in ((0, 86, 34), (8, 88, 30), (15, 90, 21), (23, 95, 20),
                            (30, 99, 13), (66, 103, 16), (75, 97, 24), (85, 94, 22),
                            (93, 88, 35), (101, 88, 26), (110, 85, 43)):
        pine = (22, 18, 58)
        for i in range(3):
            r = height * (i + 2) // 14
            y = base - height + height * i // 4
            art.draw_triangle(x, y, x - r, y + height // 2, x + r, y + height // 2,
                              color=pine, fill=True)
        box(art, x - 5, base - 2, 11, 114 - base, pine)
    for y, inset in enumerate((8, 5, 4, 3, 2, 1, 1, 1)):
        for left in (0, 112 - inset):
            box(art, left, y, inset, 1, BG)
            box(art, left, 111 - y, inset, 1, BG)


PLAY_TEXT = {"starting": "加载", "playing": "暂停", "paused": "继续", "ended": "重播", "error": "重试"}
STATUS = {
    "ready": "待播放", "starting": "加载中", "playing": "播放中",
    "paused": "已暂停", "ended": "已结束", "error": "播放失败",
}
WAVE = (5, 9, 16, 9, 22, 30, 18, 8, 13, 6, 10, 16, 23, 11, 8, 14, 29,
        21, 34, 16, 8, 12, 19, 9, 14, 6, 12, 22, 16, 8, 13, 7, 5)


class Sleeve(ui.Widget):
    def __init__(self, x, y, size):
        super().__init__(x, y, size, size)
        self.art = image.Image(112, 112, image.RGB565)
        self.alpha = 255
        self.fade = None

    def change(self, page, index, animate):
        cover(self.art, index % 3)
        if self.fade:
            page.unschedule(self.fade)
        if animate:
            self.opacity(1)
            self.fade = page.schedule(ui.Animation(1, 8, 240, self.opacity))
        else:
            self.opacity(8)

    def opacity(self, step):
        self.alpha = step * 255 // 8
        self.invalidate()

    def draw(self, screen):
        scale = self.w / 112
        screen.frame.draw_image(self.art, self.x, self.y, x_scale=scale, y_scale=scale, alpha=self.alpha)


class Waveform(ui.Widget):
    """Decorative playback indicator, independent of decoder samples."""

    def __init__(self, x, y, w, h, player):
        super().__init__(x, y, w, h)
        self.player = player
        self.phase = 0
        n = min(len(WAVE), w // 5)
        self.colors = [mix(PEACH, PINK, i, n // 2) if i <= n // 2
                       else mix(PINK, LILAC, i - n // 2, n - 1 - n // 2) for i in range(n)]

    def tick(self, now):
        p = self.player
        phase = p.elapsed // 120 % len(WAVE) if p.state in ("playing", "paused") else 0
        if phase != self.phase:
            self.phase = phase
            self.invalidate()

    def draw(self, screen):
        count = len(self.colors)
        width = max(2, self.w // count - 2)
        for i, color in enumerate(self.colors):
            h = max(2, WAVE[(i + self.phase) % len(WAVE)] * self.h // 34)
            box(screen.frame, self.x + i * self.w // count, self.y + (self.h - h) // 2,
                width, h, color, width // 2)


def stamp(seconds):
    return "%02d:%02d" % (seconds // 60, seconds % 60)


def contains(widget, x, y):
    return widget.x <= x < widget.x + widget.w and widget.y <= y < widget.y + widget.h


class PlayerUI:
    def __init__(self, screen, player):
        self.screen, self.player = screen, player
        self.page = ui.Page(bg=BG)
        self.menu = self.track = self.hide_volume = None
        self.pressed = False
        self.last_state = self.last_second = self.last_volume = None
        w, h = screen.width, screen.height
        if w < 240 or h < 172:
            raise ValueError("player needs at least 240x172")
        pad = self.pad = max(8, min(w, h) // 18)
        head = self.head = 30 if h < 220 else min(54, h // 7)
        foot = min(62, max(32, h // 6))
        bottom = self.bottom = h - pad - foot
        bw = (w - 3 * pad) // 2
        self.play = self.page.add(ui.Button(pad, bottom, bw, foot, "A", "", self.toggle,
                                            self.quieter, self.quieter, PEACH, BG))
        self.next = self.page.add(ui.Button(w - pad - bw, bottom, bw, foot, "B", "下一首",
                                            self.advance, self.louder, self.louder, PANEL, WHITE))
        self.list_button = self.page.add(ui.Badge(pad, 2, 62, head - 2, "歌单", PANEL, LILAC))
        self.minus = self.page.add(ui.Badge(w - pad - 108, 2, 32, head - 2, "-", PANEL, WHITE, 2))
        self.plus = self.page.add(ui.Badge(w - pad - 32, 2, 32, head - 2, "+", PANEL, WHITE, 2))
        self.volume = self.page.add(ui.Label(w - pad - 76, 2, 44, head - 2, "", PEACH, "center"))
        self.count = self.page.add(ui.Label(pad + 64, 2, w - 2 * pad - 174, head - 2,
                                            "", LILAC, "center"))

        # Short landscape screens put the sleeve beside the title. Tall
        # touchscreens stack it above the title and leave larger touch targets.
        top = head + pad
        time_y = bottom - head
        body = time_y - top
        if h > w and body >= 260:
            size = min(w - 2 * pad, body * 2 // 3)
            self.sleeve = self.page.add(Sleeve((w - size) // 2, top, size))
            x, y, width, height = pad, top + size, w - 2 * pad, body - size
        else:
            size = min(body, (w - 3 * pad) * 2 // 5)
            self.sleeve = self.page.add(Sleeve(pad, top + (body - size) // 2, size))
            x, y, width, height = size + 2 * pad, top, w - size - 3 * pad, body
        wave_h = max(10, min(48, height // 4))
        line = (height - wave_h) // 2
        self.title = self.page.add(ui.Label(x, y, width, line, "", WHITE))
        self.status = self.page.add(ui.Label(x, y + line, width, line, "", DIM))
        self.wave = self.page.add(Waveform(x, y + 2 * line, width, wave_h, player))
        self.current = self.page.add(ui.Label(pad, time_y, 64, head, "", WHITE, "left"))
        self.total = self.page.add(ui.Label(w - pad - 61, time_y, 64, head, "", DIM, "left"))
        span = w - 2 * pad - 132
        self.progress = self.page.add(ui.ProgressBar(pad + 66, time_y + head // 2 - 3, span, 6,
                                                      maximum=span, color=PEACH, track=PANEL))
        self.popup = self.page.layer().add(ui.Badge((w - 136) // 2, (h - 40) // 2, 136, 40,
                                                    "", LILAC, BG))
        self.popup.visible = False
        screen.show(self.page)
        self.sync()

    def toggle(self):
        self.player.press("A", False)

    def advance(self):
        self.player.press("B", False)

    def quieter(self):
        self.adjust("A")

    def louder(self):
        self.adjust("B")

    def adjust(self, key):
        self.player.press(key, True)
        self.popup.text = "音量 %d" % self.player.volume
        self.popup.visible = True
        if self.hide_volume:
            self.page.unschedule(self.hide_volume)
        self.hide_volume = self.page.schedule(ui.Timer(950, self.dismiss, repeat=False))

    def dismiss(self):
        self.popup.visible = False

    def library_page(self):
        if self.menu:
            self.back()
            return
        if not self.player.tracks:
            self.toggle()
            return
        self.dismiss()
        page = ui.Page(bg=BG)
        w, pad, head = self.screen.width, self.pad, self.head
        self.cancel = page.add(ui.Badge(pad, 2, 72, head - 2, "返回", PANEL, LILAC))
        page.add(ui.Label(pad + 84, 2, w - 2 * pad - 84, head - 2, "本地音乐", WHITE))
        self.menu = page.add(ui.Menu(pad, head + 4, w - pad * 2, self.bottom - head - 8,
                                     [t[0] for t in self.player.tracks], selected=self.player.index,
                                     row_height=max(28, head), color=LILAC))
        self.choose = page.add(ui.Button(self.play.x, self.bottom, self.play.w, self.play.h,
                                         "A", "播放", self.pick, self.back, bg=PEACH, color=BG))
        self.move = page.add(ui.Button(self.next.x, self.bottom, self.next.w, self.next.h,
                                       "B", "下移", self.down, self.down, self.down, PANEL, WHITE))
        self.screen.show(page)

    def down(self):
        self.menu.move(1)

    def pick(self):
        self.player.select(self.menu.selected)
        self.back()

    def back(self):
        self.menu = None
        self.screen.show(self.page)

    def tap(self, points):
        new = len(points) == 1 and not self.pressed
        self.pressed = bool(points)
        if not new:
            return
        x, y = points[0]
        if self.menu:
            menu = self.menu
            if contains(self.cancel, x, y):
                self.back()
            elif contains(self.choose, x, y):
                self.pick()
            elif contains(self.move, x, y):
                self.down()
            elif contains(menu, x, y):
                rows = min(len(menu.items), menu.h // menu.row_height)
                first = min(max(0, menu.selected - rows // 2), len(menu.items) - rows)
                row = (y - menu.y) // menu.row_height
                if row < rows:
                    menu.selected = first + row
                    self.pick()
            return
        for widget, action in ((self.play, self.toggle), (self.next, self.advance),
                               (self.minus, self.quieter), (self.plus, self.louder),
                               (self.list_button, self.library_page)):
            if contains(widget, x, y):
                action()
                break

    def sync(self):
        if self.menu:
            return
        p = self.player
        count = len(p.tracks)
        total = p.tracks[p.index][2] if count else 0
        if self.track is None or self.track[0] != p.index or self.track[1] != count:
            self.sleeve.change(self.page, p.index, self.track is not None)
            self.track = (p.index, count)
            self.title.text = p.tracks[p.index][0] if count else "/flash/music"
            number = p.index + 1 if count else 0
            self.count.text = ("%d/%d" if self.count.w < 92 else "%02d / %02d") % (number, count)
            self.count.scale = 1 if len(self.count.text) * 13 > self.count.w else 0
            self.total.text = stamp((total + 500) // 1000) if total else "--:--"
            self.total.scale = 1 if len(self.total.text) > 5 else 0
            self.next.text = "下一首" if count else "扫描"
            self.last_state = self.last_second = None
        if p.volume != self.last_volume:
            self.last_volume = p.volume
            self.volume.text = str(p.volume)
        if p.state != self.last_state:
            self.last_state = p.state
            self.status.text = STATUS[p.state] if count else "请添加音乐"
            self.play.text = PLAY_TEXT.get(p.state, "播放") if count else "扫描"
            self.last_second = None
        elapsed = min(p.elapsed, total) if total else p.elapsed
        if self.last_second != elapsed // 1000:
            self.last_second = elapsed // 1000
            self.current.text = self.total.text if total and p.state == "ended" else stamp(self.last_second)
            self.current.scale = 1 if len(self.current.text) > 5 else 0
        self.progress.value = self.progress.w * elapsed // total if total else 0


class Controls:
    """LPUI suppresses single-key events until a chord is fully released."""

    def __init__(self, a, b):
        self.keys = ui.Keys(a, b)
        self.chord = False

    def poll(self, view):
        event = self.keys.poll()
        a, b = self.keys.a.is_pressed(), self.keys.b.is_pressed()
        if a and b and not self.chord:
            self.chord = True
            view.library_page()
        elif not a and not b:
            self.chord = False
        if event and not self.chord:
            view.screen.page.dispatch(*event)


def main():
    try:
        from mpython import button_a, button_b
    except ImportError:
        controls = None
    else:
        controls = Controls(button_a, button_b)
    player = Player()
    with ui.Screen(backlight=70) as screen:
        try:
            import lcd_touch
        except ImportError:
            touch = None
        else:
            touch = lcd_touch.Touch()
        try:
            if not controls and not touch:
                raise RuntimeError("player needs A/B buttons or touch")
            view = PlayerUI(screen, player)
            while True:
                if controls:
                    controls.poll(view)
                if touch:
                    view.tap(touch.read())
                player.poll()
                view.sync()
                screen.update(time.ticks_ms())
                time.sleep_ms(12)
        finally:
            try:
                player.close()
            finally:
                if touch:
                    touch.deinit()


if __name__ == "__main__":
    main()
