# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0
"""Starport Express for Z20. Collect 30 stars before losing three hearts.

Use firmware with the lpui package. A changes flight lanes.
B starts, pauses or resumes. During a pause A resets the round.
"""

import random
import time

import image
import lpui as ui
from lpui.animation import Animation, Timer
from lpui.game import Collision, GameView, Sprite, TileMap
from mpython import button_a, button_b


LANES = (34, 101)
SPACING = 120
GOAL = 30
GOLD = (255, 215, 83)
CORAL = (255, 77, 103)


def pixels(rows, scale=2):
    """Each digit indexes a shared palette. Dots stay transparent."""
    art = image.Image(len(rows[0]) * scale, len(rows) * scale, image.GRAYSCALE)
    art.clear()
    for y, row in enumerate(rows):
        for x, digit in enumerate(row):
            if digit != ".":
                ui.box(art, x * scale, y * scale, scale, scale, int(digit))
    return art


def sky(kind):
    """Four reusable tiles form the night sky, ringed planet and city."""
    tile = image.Image(80, 72, image.RGB565)
    for y in range(72):
        t = y + (72 if kind >= 2 else 0)
        ui.box(tile, 0, y, 80, 1, (23 + t * 3 // 5, 23 + t // 6, 62 + t // 2))
    for i in range(14):
        x = (47 * i + kind * 31) % 80
        y = (29 * i + 3 * i * i + kind * (11 + i)) % 70
        tile.set_pixel(x, y, ui.MUTED)
    if kind == 1:
        tile.draw_circle(41, 31, 21, color=(114, 80, 176), fill=True)
        tile.draw_circle(36, 27, 16, color=(147, 106, 197), fill=True)
        tile.draw_ellipse(41, 31, 37, 6, -20, color=(207, 153, 212), thickness=2)
    if kind >= 2:
        for x in range(0, 80, 8):
            top = 44 + (7 * x + 11 * kind) % 23
            ui.box(tile, x, top, 8, 72 - top, (37, 29, 77))
            for y in range(top + 3, 70, 5):
                ui.box(tile, x + 2, y, 2, 2, (109, 98, 165))
        for x in range(0, 80, 16):
            top = 54 + (x * 3 + 7 * kind) % 13
            ui.box(tile, x, top, 14, 72 - top, ui.BG)
            ui.box(tile, x + 4, top + 3, 6, 2, ui.MINT if x == 16 else ui.PANEL)
    for x in range(0, 80, 16):
        ui.box(tile, x, 29 if kind >= 2 else 34, 7, 1, (162, 127, 186))
    return tile


class Game:
    def __init__(self, screen):
        page = self.page = ui.Page()
        colors = image.Image(256, 1, image.RGB565)
        colors.clear()
        for i, color in enumerate((ui.BG, CORAL, ui.INK, (175, 155, 234), ui.MINT,
                                   GOLD, (255, 132, 46), (36, 82, 134), (146, 30, 90))):
            colors.set_pixel(i + 1, 0, color)
        opacity = image.Image(256, 1, image.GRAYSCALE)
        opacity.clear()
        opacity.draw_line(1, 0, 255, 0, color=255)

        def sprite(art, x=0, y=0):
            return Sprite(x, y, art, color_palette=colors, alpha_palette=opacity)

        hull = (
            "....111.........", "....122111111...", ".....123355551..",
            "..7113335885531.", "7667333335553331", ".771333333333321",
            "...114444444221.", "....1221111111..", "....111.........",
        )
        ship = pixels(hull, 3)
        pulse = pixels(hull, 3)
        ui.box(pulse, 0, 9, 9, 9, 0)
        ui.box(pulse, 3, 12, 6, 3, 6)
        star = pixels((
            ".....7.....", "....767....", "....636....", "77776667777",
            "76336666667", ".766666667.", "..7666667..", "..6667666..",
            ".7667.7667.", ".767...767.", ".77.....77.",
        ))
        mine = pixels((
            ".....2.....", ".2..929..2.", "..9222229..", "..2111112..",
            ".921313129.", "29211111292", ".921222129.", "..2111112..",
            "..9222229..", ".2..929..2.", ".....2.....",
        ))
        heart = pixels((".22...22.", "2322.2222", "222222222", "922222229",
                        ".9222229.", "..92229..", "...929...", "....9...."))

        page.add(ui.Label(12, 3, 100, 30, "星港快递"))
        page.add(GameView(118, 6, 22, 22)).add(sprite(star))
        self.score = page.add(ui.Label(146, 3, 84, 30, "", GOLD, scale=2))
        lives = page.add(GameView(236, 10, 72, 16))
        self.hearts = [lives.add(sprite(heart, x)) for x in (0, 27, 54)]
        tiles = TileMap([sky(i) for i in range(4)], [[0, 0, 1, 0], [2, 3, 3, 2]])
        view = page.add(GameView(0, 38, 320, 144, tiles=tiles))
        self.gates = [(view.add(sprite(star)), view.add(sprite(mine))) for _ in range(3)]
        self.ship = view.add(sprite(ship, 18))
        self.banner = page.layer().add(ui.Badge(74, 90, 172, 32, "", ui.BG, ui.MINT))
        self.a = page.add(ui.Button(12, 194, 142, 38, "A", "换轨", self.switch, self.switch, bg=ui.MINT))
        self.b = page.add(ui.Button(166, 194, 142, 38, "B", "开始", self.toggle, self.toggle))
        # At most one step per update. A slow display never causes a burst of missed gates.
        page.schedule(Timer(40, self.step))
        self.exhaust = page.schedule(Animation.frames((ship, pulse), 160, self._animate))
        self.reset()
        screen.show(page)

    def _animate(self, frame):
        self.ship.image = frame

    def _state(self, state):
        self.state = state
        self.a.text = "换轨" if state in ("ready", "play") else "复位"
        self.b.text = {"ready": "开始", "play": "暂停", "paused": "继续"}.get(state, "再来")
        self.banner.text = {"ready": "收星星  躲红雷", "paused": "已暂停",
                            "lost": "护盾耗尽", "won": "全部送达"}.get(state, "")
        self.banner.visible = state != "play"
        if state == "play":
            self.exhaust.resume()
        else:
            self.exhaust.pause()

    def _hud(self):
        self.score.text = "%02d/%02d" % (self.stars, GOAL)
        for i, heart in enumerate(self.hearts):
            heart.alpha = 255 if i < self.lives else 55

    def reset(self):
        self.lives, self.stars, self.lane = 3, 0, 0
        self.ship.y = LANES[0] - self.ship.h // 2
        for i, (star, mine) in enumerate(self.gates):
            self._place(star, mine, 132 + i * SPACING, i % 2)
        self._hud()
        self._state("ready")

    @staticmethod
    def _place(star, mine, x, safe):
        star.move_to(x, LANES[safe] - star.h // 2)
        mine.move_to(x, LANES[1 - safe] - mine.h // 2)

    def switch(self):
        if self.state not in ("ready", "play"):
            self.reset()
            return
        self.lane = 1 - self.lane
        self.ship.y = LANES[self.lane] - self.ship.h // 2

    def toggle(self):
        if self.state in ("lost", "won"):
            self.reset()
        self._state("paused" if self.state == "play" else "play")

    def step(self):
        if self.state != "play":
            return
        speed = min(7, 3 + self.stars // 5)
        for star, mine in self.gates:
            star.x -= speed
            mine.x -= speed
            # The nose and exhaust are decorative. Use a circular cockpit hitbox.
            target = star if Collision.rect(self.ship, star) else mine
            if not Collision.circle(self.ship.x + 28, LANES[self.lane], 12,
                                    target.x + 11, target.y + 11, 10):
                continue
            if target is star:
                self.stars += 1
            else:
                self.lives -= 1
            self._hud()
            if not self.lives or self.stars == GOAL:
                self._state("won" if self.lives else "lost")
                return
            # Recycle both sprites as a pair so switching cannot score the same gate twice.
            self._place(star, mine, star.x + SPACING * len(self.gates), random.getrandbits(1))


def main():
    with ui.Screen(keys=ui.Keys(button_a, button_b)) as screen:
        Game(screen)
        while True:
            screen.update()
            time.sleep_ms(8)


if __name__ == "__main__":
    main()
