# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0
"""Ledong V2 MQTT panel for a trusted LAN with a plain TCP broker.

On the board, save mqtt_config.py alongside this script. Set these variables
in that private file and keep it out of the repository:

    SSID = ""       # Wi-Fi name, case sensitive
    WIFI_KEY = ""
    SERVER = ""     # Broker IPv4 address
    PORT = 1883
    USER = b""
    PASSWORD = b""

Subscribe to labplus_led on a second client before pressing A. The counter
tracks broker acknowledgements. Publish text to labplus_sub for the display.
An idle SoftAP sharing the broker IP is switched off to avoid local routing.
"""

import time
import select
import network
import mpython
import lpui as ui
from umqtt.simple import MQTTClient, MQTTException
from mqtt_config import SSID, WIFI_KEY, SERVER, PORT, USER, PASSWORD

TX = b"labplus_led"
RX = b"labplus_sub"
MESSAGE = b"hello"
BG = (9, 17, 31)
INK = (13, 36, 46)
WHITE = (239, 248, 255)
DIM = (152, 175, 201)
GREEN = (91, 235, 196)
BLUE = (133, 188, 255)
ORANGE = (255, 187, 104)
PANEL = (26, 43, 66)
ticks = time.ticks_ms
elapsed = time.ticks_diff


def arrow(img, x, y, up, color):
    d = -1 if up else 1
    img.draw_line(x, y - 5*d, x, y + 5*d, color=color, thickness=2)
    for dx in (-5, 5):
        img.draw_line(x, y + 5*d, x + dx, y, color=color, thickness=2)


def preview(payload):
    if not payload:
        return "(empty)"
    try:
        value = payload[:128].decode("utf-8")
    except UnicodeError:
        return "[binary] %d bytes" % len(payload)
    out = ""
    units = 0
    for c in value:
        units += 1 if ord(c) < 128 else 2
        if units > 20:
            return out + "..."
        out += c if ord(c) >= 32 else " "
    return out


class Header(ui.Widget):
    def __init__(self):
        super().__init__(0, 0, 320, 32)
        self.state = (False, "连 WiFi", False)

    def set(self, wifi, status, online=False):
        if self.state != (wifi, status, online):
            self.state = (wifi, status, online)
            self.invalidate()

    def draw(self, s):
        wifi, status, online = self.state
        for i in range(4):
            ui.box(s.frame, 11 + i*5, 20 - i*4, 3, 4 + i*4, GREEN if wifi else DIM, 1)
        s.text(37, 1, 141, 30, SSID, WHITE)
        color = GREEN if online else ORANGE
        ui.box(s.frame, 183, 4, 129, 24, (16, 57, 54) if online else (58, 42, 33), 12)
        s.frame.draw_circle(197, 16, 3, color=color, fill=True)
        s.text(206, 3, 105, 26, status, color)


class Channel(ui.Widget):
    def __init__(self, tx):
        super().__init__(8, 34 if tx else 94, 304, 55)
        self.tx = tx
        self.count = 0
        self.status = "离线"
        self.message = MESSAGE.decode() if tx else "等待消息"

    def show(self, status):
        if status != self.status:
            self.status = status
            self.invalidate()

    def receive(self, topic, data):
        if topic == RX:
            self.message = preview(data)
            self.count += 1
            self.invalidate()

    def draw(self, s):
        y, tx = self.y, self.tx
        color = INK if tx else BLUE
        ui.box(s.frame, 8, y, 304, 55, GREEN if tx else PANEL, 11)
        arrow(s.frame, 24, y+14, tx, color)
        s.text(36, y+1, 138, 25, (TX if tx else RX).decode(), color)
        s.text(36, y+25, 170 if tx else 268, 28, self.message,
               INK if tx else WHITE if self.count else DIM)
        s.text(169 if tx else 225, y+1, 44 if tx else 73, 25,
               "%03d" % self.count, color, "right")
        if tx:
            ui.box(s.frame, 222, y+9, 80, 37, INK, 10)
            ui.box(s.frame, 228, y+16, 22, 23, GREEN, 6)
            s.text(233, y+15, 16, 25, "A", INK)
            s.text(255, y+11, 45, 32, self.status, WHITE)


class Footer(ui.Widget):
    def __init__(self):
        super().__init__(0, 150, 320, 22)

    def draw(self, s):
        s.text(12, 149, 115, 23, "MQTT / V2", BLUE)
        s.text(128, 149, 180, 23, "%s:%d" % (SERVER, PORT), DIM, "right")


class TimedSocket:
    # umqtt.simple.wait_msg restores blocking mode after the first byte.
    # Keep subsequent reads bounded even if a packet stops midway.
    def __init__(self, sock):
        self.read, self.write, self.close = sock.read, sock.write, sock.close
        self.timeout = sock.settimeout

    def setblocking(self, on):
        self.timeout(3 if on else 0)


class Link(MQTTClient):
    def __init__(self, callback):
        super().__init__(b"v2-" + mpython.uuid().encode(), SERVER, PORT, USER, PASSWORD, 40)
        self.set_callback(callback)
        self.poll = select.poll()
        self.pending = False

    def open(self):
        # A local SoftAP at the broker IP can route TCP back to this board.
        # Check only after STA connects. Never disconnect hotspot clients.
        ap = network.WLAN(network.AP_IF)
        if ap.active() and ap.ifconfig()[0] == self.server:
            if ap.status("stations"):
                raise OSError("AP BUSY")
            ap.active(False)
            time.sleep_ms(300)
        self.connect(timeout=3)
        self.poll.register(self.sock, select.POLLIN)
        self.sock = TimedSocket(self.sock)
        self.subscribe(RX)
        self.last_ping = ticks()

    def wait_msg(self):
        op = super().wait_msg()
        if op is None:
            self.pending = False
        return op

    def step(self, now):
        if self.poll.poll(0):
            self.wait_msg()
        age = elapsed(now, self.last_ping)
        if self.pending and age > 6500:
            raise OSError(110)
        if age > 16000:
            self.ping()
            self.pending = True
            self.last_ping = now

    def close(self):
        if self.sock is not None:
            self.sock.close()
            self.sock = None


def run(screen):
    page = ui.Page(bg=BG)
    header = page.add(Header())
    tx = page.add(Channel(True))
    rx = page.add(Channel(False))
    page.add(Footer())
    screen.show(page)
    screen.update()
    sta = network.WLAN(network.STA_IF)
    keys = ui.Keys(mpython.button_a, mpython.button_b)
    link = None
    next_wifi = next_mqtt = ticks()
    feedback = None
    try:
        while True:
            now = ticks()
            key = keys.poll()
            wifi = sta.isconnected() and sta.config("ssid") == SSID
            if not wifi:
                if link:
                    link.close()
                    link = None
                tx.show("离线")
                header.set(False, "连 WiFi")
                if elapsed(now, next_wifi) >= 0:
                    try:
                        sta.active(True)
                        if sta.isconnected():
                            sta.disconnect()
                        sta.connect(SSID, WIFI_KEY)
                        next_wifi = time.ticks_add(now, 15000)
                    except (OSError, RuntimeError):
                        next_wifi = time.ticks_add(now, 3000)
            elif link or elapsed(now, next_mqtt) >= 0:
                try:
                    if not link:
                        header.set(True, "MQTT...")
                        screen.update()
                        link = Link(rx.receive)
                        link.open()
                        header.set(True, "MQTT 在线", True)
                        tx.show("发布")
                        key = feedback = None
                    link.step(ticks())
                    if key in (("A", "click"), ("A", "hold")):
                        tx.show("发送")
                        screen.update()
                        link.publish(TX, MESSAGE, qos=1)
                        tx.count += 1
                        tx.show("成功")
                        feedback = ticks()
                    elif feedback is not None and elapsed(now, feedback) > 1000:
                        tx.show("发布")
                        feedback = None
                except (OSError, MQTTException, AssertionError, IndexError, TypeError) as e:
                    if link:
                        link.close()
                        link = None
                    code = str(e.args[0]) if e.args else "ERR"
                    if code == "AP BUSY":
                        header.set(True, "AP 冲突")
                    else:
                        header.set(True, ("AUTH " if isinstance(e, MQTTException) else "MQTT ") + code[:6])
                    tx.show("离线")
                    next_mqtt = time.ticks_add(ticks(), 5000)
            screen.update()
            time.sleep_ms(16)
    finally:
        if link:
            link.close()


with ui.Screen(backlight=75) as screen:
    run(screen)
