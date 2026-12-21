# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0
"""Ledong Max • LVGL 9 and the native background audio player."""
import audio
import gc
import json
import lvgl as lv
import lvgl_port
import network
import os
import random
import time

HOME = "/flash/player/"
MUSIC = "/flash/music/"
BG, PANEL, INK, DIM, AQUA = 0x070E21, 0x101C36, 0xF4F8FF, 0xA3B4D4, 0x28F3DF
ONLINE = [
    ("拔萝卜", "http://cdn.makeymonkey.com/test/32_%E6%8B%94%E8%90%9D%E5%8D%9C.mp3", 130, "40 kbps"),
    ("两只老虎", "http://cdn.makeymonkey.com/test/33_%E4%B8%A4%E5%8F%AA%E8%80%81%E8%99%8E.mp3", 118, "40 kbps"),
]
LOCAL = {"Carefree96.mp3": ("Carefree", 205), "Monkeys96.mp3": ("Monkeys Spinning Monkeys", 125)}


def library():
    songs = ONLINE[:]
    try:
        names = sorted(os.listdir(MUSIC))
    except OSError:
        names = []
    for name in names:
        if name.lower().endswith(".mp3") and not name.startswith("."):
            title, length = LOCAL.get(name, (name[:-4], 0))
            songs.append((title, MUSIC + name, length, "96 kbps" if length else ""))
    return songs


def stamp(value):
    return "%02d:%02d" % (value // 60, value % 60)


def load(name, default):
    try:
        with open(HOME + name) as f:
            return json.load(f)
    except (ValueError, OSError):
        return default


def color(obj, rgb):
    obj.set_style_bg_color(lv.color_hex(rgb), 0)


def panel(parent, x, y, w, h, rgb, radius=0):
    o = lv.obj(parent)
    o.set_size(w, h)
    o.set_pos(x, y)
    o.set_style_pad_all(0, 0)
    o.set_style_border_width(0, 0)
    o.set_style_radius(radius, 0)
    o.set_style_bg_opa(255, 0)
    o.remove_flag(lv.obj.FLAG.SCROLLABLE)
    o.remove_flag(lv.obj.FLAG.CLICKABLE)
    color(o, rgb)
    return o


def label(parent, x, y, text, rgb=INK, scale=256):
    o = lv.label(parent)
    o.set_style_text_color(lv.color_hex(rgb), 0)
    o.set_pos(x, y)
    o.set_text(text)
    if scale != 256:
        o.set_style_transform_pivot_x(0, 0)
        o.set_style_transform_pivot_y(0, 0)
        o.set_style_transform_scale(scale, 0)
    return o


def read_pixels(f, size):
    buf = bytearray(size)
    if f.readinto(buf) != size:
        raise ValueError("Incomplete player graphics")
    return buf


def canvas(parent, x, y, pixels, w=44, h=44):
    obj = lv.canvas(parent)
    obj.set_buffer(pixels, w, h, lv.COLOR_FORMAT.RGB565)
    obj.set_pos(x, y)
    obj.remove_flag(lv.obj.FLAG.CLICKABLE)
    return obj


def clip(text, units):
    used = 0
    for i, ch in enumerate(text):
        used += 2 if ord(ch) > 127 else 1
        if used > units:
            return text[:i] + "..."
    return text


class DisplayPump:
    """Keep this LVGL 9 screen usable after the S31 port stops scheduling."""

    def __init__(self):
        self.last_tick = time.ticks_ms()
        self.manual = False
        self.timer = lv.timer_create(self.heartbeat, 250, None)

    def heartbeat(self, timer):
        self.last_tick = time.ticks_ms()

    def poll(self):
        if not self.manual and time.ticks_diff(time.ticks_ms(), self.last_tick) > 1200:
            # Only take over if the port confirms its scheduler has stopped.
            # A slow Python operation alone must not start a second handler.
            try:
                lvgl_port.flush()
            except OSError as exc:
                if "main loop after init" not in str(exc):
                    raise
                self.manual = True
                print("LVGL scheduler stopped, using main loop")
                return True
        if self.manual:
            lv.timer_handler()
        return False

    def close(self):
        self.timer.delete()


class Player:
    def __init__(self):
        self.songs = library()
        self.index = 2 if len(self.songs) > 2 else 0
        self.view = self.page = 0
        self.liked = load("likes.json", [])
        self.volume = 12
        self.action = self.level = None
        self.active = self.connecting = self.paused = False
        self.repeat = self.shuffle = False
        self.elapsed = self.last_activity = 0
        self.last_second = -1
        self.wifi_until = None
        self.sta = network.WLAN(network.STA_IF)
        self.root = lv.screen_active()
        self.root.remove_flag(lv.obj.FLAG.SCROLLABLE)
        color(self.root, BG)
        with open(HOME + "icons.rgb", "rb") as f:
            self.icons = [read_pixels(f, 44 * 44 * 2) for _ in range(12)]
        with open(HOME + "orbit.rgb", "rb") as f:
            self.art = read_pixels(f, 456 * 208 * 2)
        self.callbacks = []
        self.draw()
        self.select(self.index)

    def bind(self, obj, key):
        def dispatch(event):
            if self.action not in ("up", "down"):
                self.action = key
        self.callbacks.append(dispatch)
        obj.add_flag(lv.obj.FLAG.CLICKABLE)
        obj.add_event_cb(dispatch, lv.EVENT.CLICKED, None)

    def button(self, x, y, size, icon, key, bg=BG, parent=None):
        btn = panel(parent if parent is not None else self.root, x, y, size, size, bg, size // 2)
        image = canvas(btn, (size - 44) // 2, (size - 44) // 2, self.icons[icon])
        self.bind(btn, key)
        return image

    def icon(self, obj, n):
        obj.set_buffer(self.icons[n], 44, 44, lv.COLOR_FORMAT.RGB565)
        obj.invalidate()

    def draw(self):
        root = self.root
        for i, h in enumerate((10, 20, 28, 16, 23)):
            panel(root, 18 + 7 * i, 39 - h, 4, h, AQUA, 2)
        label(root, 65, 9, "Ledong MAX", INK, 318)
        self.net = label(root, 251, 13, "", AQUA, 190)
        self.vol = label(root, 404, 12, "12%", INK, 220)
        frame = panel(root, 12, 48, 456, 208, PANEL, 18)
        frame.set_style_clip_corner(True, 0)
        canvas(frame, 0, 0, self.art, 456, 208)
        badge = panel(frame, 12, 155, 205, 40, BG, 20)
        panel(badge, 13, 15, 10, 10, AQUA, 5)
        self.state = label(badge, 31, 7, "准备就绪", INK, 234)
        self.title = label(root, 20, 269, "", INK, 326)
        self.info = label(root, 21, 313, "", DIM, 224)
        self.heart = self.button(405, 270, 62, 6, "like")
        panel(root, 22, 354, 436, 7, 0x354669, 4)
        self.bar = panel(root, 22, 354, 1, 7, AQUA, 4)
        self.dot = panel(root, 15, 349, 17, 17, AQUA, 9)
        self.clock = label(root, 20, 368, "00:00", DIM, 220)
        self.length = label(root, 398, 368, "", DIM, 220)
        self.button(10, 406, 62, 4, "shuffle")
        self.button(102, 406, 62, 2, "prev")
        self.play = self.button(198, 395, 84, 0, "play", AQUA)
        self.button(316, 406, 62, 3, "next")
        self.button(406, 406, 62, 5, "repeat")
        self.mode1 = label(root, 22, 466, "随机", DIM, 195)
        self.mode2 = label(root, 415, 466, "循环", DIM, 195)
        self.speaker = self.button(8, 488, 58, 10, "mute")
        self.button(412, 488, 58, 9, "stop")
        s = self.slider = lv.slider(root)
        s.set_size(318, 9)
        s.set_pos(80, 513)
        s.set_range(0, 100)
        s.set_value(self.volume, 0)
        s.set_style_bg_color(lv.color_hex(AQUA), lv.PART.INDICATOR)
        s.set_style_bg_color(lv.color_hex(AQUA), lv.PART.KNOB)
        s.set_ext_click_area(18)

        def volume_changed(event):
            self.level = s.get_value()
        self.callbacks.append(volume_changed)
        s.add_event_cb(volume_changed, lv.EVENT.VALUE_CHANGED, None)
        queue = panel(root, 0, 550, 480, 304, PANEL, 22)
        self.heading = label(queue, 20, 17, "播放列表", INK, 284)
        self.count = label(queue, 165, 19, "", DIM, 215)
        for x, txt, action in [(262, "<", "up"), (346, ">", "down")]:
            btn = panel(queue, x, 4, 50, 48, PANEL)
            label(btn, 16, 9, txt, AQUA, 294)
            self.bind(btn, action)
        self.pages = label(queue, 310, 18, "", DIM, 196)
        self.button(410, 2, 52, 8, "filter", PANEL, queue)
        self.rows = []
        for i in range(3):
            row = panel(queue, 10, 58 + 80 * i, 460, 74, PANEL, 14)
            self.bind(row, i)
            row.remove_flag(lv.obj.FLAG.GESTURE_BUBBLE)
            row.add_event_cb(self.swipe, lv.EVENT.GESTURE, None)
            disc = panel(row, 12, 10, 54, 54, 0x114681, 27)
            panel(disc, 19, 19, 16, 16, PANEL, 8)
            panel(disc, 24, 24, 6, 6, INK, 3)
            self.rows.append((row, disc, label(row, 81, 8, ""),
                              label(row, 81, 40, "", DIM, 196), label(row, 378, 23, "", DIM, 224)))

    def swipe(self, event):
        direction = lv.indev_active().get_gesture_dir()
        if direction in (lv.DIR.TOP, lv.DIR.LEFT):
            self.action = "down"
        elif direction in (lv.DIR.BOTTOM, lv.DIR.RIGHT):
            self.action = "up"

    def refresh(self):
        self.items = [i for i, song in enumerate(self.songs)
                      if self.view == 0 or (self.view == 1 and song[1].startswith("/"))
                      or (self.view == 2 and song[1].startswith("http"))
                      or (self.view == 3 and song[1] in self.liked)]
        pages = max(1, (len(self.items) + 2) // 3)
        self.page %= pages
        self.heading.set_text(("播放列表", "本地音乐", "网络音乐", "我的收藏")[self.view])
        self.count.set_text("%02d" % len(self.items))
        self.pages.set_text("%d/%d" % (self.page + 1, pages))
        for i, (row, disc, name, detail, length) in enumerate(self.rows):
            k = self.page * 3 + i
            if k >= len(self.items):
                row.add_flag(lv.obj.FLAG.HIDDEN)
                continue
            row.remove_flag(lv.obj.FLAG.HIDDEN)
            n = self.items[k]
            title, path, seconds, rate = self.songs[n]
            selected = n == self.index
            color(row, 0x08434F if selected else PANEL)
            color(disc, (0x357EF1, 0x754DDF, 0x158886, 0xAD4B91)[n % 4])
            name.set_text(clip(title, 20))
            name.set_style_text_color(lv.color_hex(AQUA if selected else INK), 0)
            detail.set_text("HTTP  /  MP3" if path.startswith("http") else ("Kevin MacLeod" if seconds else "本地 MP3"))
            length.set_text(stamp(seconds) if seconds else "--:--")

    def select(self, idx):
        self.index = idx
        title, path, seconds, rate = self.songs[idx]
        self.title.set_text(clip(title, 22))
        self.info.set_text(("网络" if path.startswith("http") else "本地") + "  /  MP3  " + rate)
        self.length.set_text(stamp(seconds) if seconds else "--:--")
        self.icon(self.heart, 7 if path in self.liked else 6)
        self.elapsed = 0
        self.last_second = -1
        self.refresh()
        if idx in self.items and self.page != self.items.index(idx) // 3:
            self.page = self.items.index(idx) // 3
            self.refresh()


    def stop(self, message="已停止"):
        if self.active:
            audio.stop()
            time.sleep_ms(120)
        self.active = self.connecting = self.paused = False
        self.elapsed = 0
        self.icon(self.play, 0)
        self.state.set_text(message)

    def join_wifi(self):
        if self.sta.isconnected() or self.wifi_until is not None:
            return True
        cfg = load("wifi.json", {})
        if not cfg.get("ssid"):
            return False
        try:
            self.sta.active(True)
            self.sta.connect(cfg["ssid"], cfg.get("password", ""))
        except (OSError, RuntimeError, ValueError):
            return False
        self.wifi_until = time.ticks_add(time.ticks_ms(), 12000)
        self.net.set_text("Wi-Fi ...")
        return True

    def start(self, idx):
        self.stop()
        self.select(idx)
        if self.songs[idx][1].startswith("http") and not self.sta.isconnected():
            if not self.join_wifi():
                self.state.set_text("请检查 Wi-Fi")
                return
            self.state.set_text("连接 Wi-Fi")
            self.connecting = True
            self.deadline = self.wifi_until or time.ticks_add(time.ticks_ms(), 12000)
            return
        self.launch()

    def launch(self):
        self.connecting = False
        self.state.set_text("正在缓冲")
        gc.collect()
        audio.set_volume(self.volume)
        source = self.songs[self.index][1]
        try:
            audio.play(source)
        except OSError as exc:
            if "ESP_FAIL" not in str(exc):
                raise
            print("Audio init", exc)
            self.stop("音频初始化失败")
            return
        self.active = True
        self.started = False
        self.last_activity = time.ticks_ms()
        self.deadline = time.ticks_add(self.last_activity, 15000)
        self.icon(self.play, 1)

    def advance(self, delta, auto=False):
        if not self.items:
            self.stop()
            return
        if self.repeat and auto and self.index in self.items:
            self.start(self.index)
            return
        n = len(self.items)
        if self.shuffle and n > 1:
            delta = 1 + random.getrandbits(16) % (n - 1)
        pos = self.items.index(self.index) if self.index in self.items else -delta
        self.start(self.items[(pos + delta) % n])

    def handle(self, key):
        if isinstance(key, int):
            k = self.page * 3 + key
            if k < len(self.items):
                self.start(self.items[k])
        elif key == "play":
            if self.connecting:
                self.stop()
            elif not self.active:
                self.start(self.index)
            elif self.paused:
                audio.resume()
            elif self.started:
                audio.pause()
        elif key == "stop":
            self.stop()
        elif key in ("prev", "next"):
            self.advance(1 if key == "next" else -1)
        elif key in ("up", "down"):
            self.page += 1 if key == "down" else -1
            self.refresh()
        elif key == "filter":
            self.view = (self.view + 1) % 4
            self.page = 0
            self.refresh()
        elif key == "like":
            path = self.songs[self.index][1]
            if path in self.liked:
                self.liked.remove(path)
            else:
                self.liked.append(path)
            self.icon(self.heart, 7 if path in self.liked else 6)
            self.refresh()
            self.save_likes = True
        elif key == "mute":
            if self.volume:
                self.before_mute = self.volume
            self.level = 0 if self.volume else getattr(self, "before_mute", 18)
            self.slider.set_value(self.level, 0)
        elif key in ("shuffle", "repeat"):
            self.shuffle = key == "shuffle" and not self.shuffle
            self.repeat = key == "repeat" and not self.repeat
            self.mode1.set_style_text_color(lv.color_hex(AQUA if self.shuffle else DIM), 0)
            self.mode2.set_style_text_color(lv.color_hex(AQUA if self.repeat else DIM), 0)
            self.mode2.set_text("单曲" if self.repeat else "循环")

    def tick(self):
        key = self.action
        self.action = None
        if key is not None:
            self.handle(key)
        if self.level is not None:
            level = self.level
            self.level = None
            if level != self.volume:
                self.volume = level
                audio.set_volume(level)
                self.vol.set_text("%d%%" % level)
                self.icon(self.speaker, 10 if level else 11)
        now = time.ticks_ms()
        if self.connecting:
            if self.sta.isconnected():
                self.launch()
                return
            if time.ticks_diff(now, self.deadline) >= 0:
                self.stop("Wi-Fi 超时")
        if self.active:
            status = audio.player_status()
            if status == 4:
                self.advance(1, True)
                return
            if status in (3, 5):
                self.stop("播放失败")
            elif status == 1:
                if not self.started or self.paused:
                    self.state.set_text("正在播放")
                    self.started = True
                    self.paused = False
                    self.icon(self.play, 1)
                else:
                    self.elapsed += max(0, time.ticks_diff(now, self.last_activity))
            elif status == 2 and not self.paused:
                self.paused = True
                self.state.set_text("已暂停")
                self.icon(self.play, 0)
            elif not self.started and time.ticks_diff(now, self.deadline) >= 0:
                self.stop("缓冲超时")
            self.last_activity = now
        # Do not write the FAT volume while the native decoder owns a file.
        if not self.active and self.save_likes:
            self.save_likes = False
            self.persist()
        sec = self.elapsed // 1000
        if sec != self.last_second:
            self.last_second = sec
            duration = self.songs[self.index][2]
            if duration:
                sec = min(sec, duration)
            x = (436 * sec // duration) if duration else 0
            self.clock.set_text(stamp(sec))
            self.bar.set_width(max(1, x))
            self.dot.set_x(15 + x)
        if time.ticks_diff(now, self.next_net) >= 0:
            self.next_net = time.ticks_add(now, 1000)
            online = self.sta.isconnected()
            if online or (self.wifi_until is not None and time.ticks_diff(now, self.wifi_until) >= 0):
                self.wifi_until = None
            status = "Wi-Fi ON" if online else ("Wi-Fi ..." if self.wifi_until is not None else "Wi-Fi OFF")
            if status != self.connected:
                self.connected = status
                self.net.set_text(status)

    def persist(self):
        try:
            with open(HOME + "likes.json", "w") as f:
                json.dump(self.liked, f)
        except OSError as exc:
            print("Favorites", exc)

    def run(self):
        self.connected = None
        self.save_likes = False
        self.join_wifi()
        self.next_net = time.ticks_ms()
        pump = DisplayPump()
        try:
            while True:
                try:
                    self.tick()
                except (OSError, ValueError, RuntimeError) as exc:
                    print("Playback", exc)
                    self.stop("播放失败")
                if pump.poll() and self.active:
                    # Release the shared bus if playback coincided with input loss.
                    self.stop("触摸异常，已停止")
                time.sleep_ms(25 if pump.manual else 60)
        finally:
            pump.close()
            self.stop()
            if self.save_likes:
                self.persist()


def run():
    audio.player_init()
    try:
        lvgl_port.init()
        try:
            ui = Player()
            ui.run()
        finally:
            lvgl_port.deinit()
    finally:
        try:
            audio.stop()
        finally:
            audio.player_deinit()


if __name__ == "__main__":
    run()
