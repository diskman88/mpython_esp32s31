# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Check sprite composition against small in-memory pixel grids."""
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from modules.labplus.lpui import Page, Screen, Widget
from modules.labplus.lpui.game import Collision, GameView, Sprite, TileMap


class Pixels:
    """One channel is enough to observe cropping, layer order and blending."""

    def __init__(self, width, height, value=0):
        self.rows = [[value] * width for _ in range(height)]

    def width(self):
        return len(self.rows[0])

    def height(self):
        return len(self.rows)

    def draw_rectangle(self, x, y, w, h, *, color, fill):
        assert fill and 0 <= x < x + w <= self.width() and 0 <= y < y + h <= self.height()
        for row in self.rows[y:y + h]:
            row[x:x + w] = [color] * w

    def draw_image(self, image, x, y, *, roi=None, alpha=255, alpha_palette=None, color_palette=None):
        sx, sy, w, h = roi or (0, 0, image.width(), image.height())
        assert 0 <= sx < sx + w <= image.width() and 0 <= sy < sy + h <= image.height()
        assert 0 <= x < x + w <= self.width() and 0 <= y < y + h <= self.height()
        for i in range(h):
            dest = self.rows[y + i]
            for j in range(w):
                src = image.rows[sy + i][sx + j]
                opacity = alpha if alpha_palette is None else alpha * alpha_palette.rows[0][src] // 255
                value = src if color_palette is None else color_palette.rows[0][src]
                dest[x + j] = (value * opacity + dest[x + j] * (255 - opacity)) // 255


class GameTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(sys.modules, image=SimpleNamespace(Image=Pixels, RGB565=0)))
        self.lcd = SimpleNamespace(width=lambda: 100, height=lambda: 32, write=Mock(), update=Mock())
        self.screen = Screen(self.lcd)
        self.page = Page(bg=9)
        self.view = self.page.add(GameView(4, 3, 10, 6, bg=0))
        self.frame = self.screen.frame
        self.screen.show(self.page)

    def test_clipped_motion_restores_old_pixels_and_skips_offscreen_changes(self):
        image = Pixels(3, 2)
        image.rows = [[1, 2, 3], [4, 5, 6]]
        sprite = self.view.add(Sprite(-1, -1, image))
        self.screen.update()
        self.assertEqual(self.frame.rows[3][3:7], [9, 5, 6, 0])
        self.assertEqual(self.frame.rows[2][4], 9)
        sprite.move_to(9, 5)
        self.screen.update()
        self.assertCountEqual(self.lcd.update.call_args.kwargs["regions"], [(4, 3, 2, 1), (13, 8, 1, 1)])
        self.assertEqual(self.frame.rows[3][4:6], [0, 0])
        self.assertEqual(self.frame.rows[8][12:15], [0, 1, 9])
        self.assertEqual(self.frame.rows[9][13], 9)
        sprite.x = 20
        self.screen.update()
        self.assertEqual(self.frame.rows[8][13], 0)
        sprite.y = 11
        self.assertFalse(self.screen.update())

    def test_recompose_intersecting_translucent_sprites_in_order(self):
        lower = self.view.add(Sprite(0, 0, Pixels(2, 1, 100)))
        colors = Pixels(256, 1, 200)
        opacity = Pixels(256, 1, 255)
        opacity.rows[0][0] = 0
        image = Pixels(3, 1, 1)
        image.rows[0][0] = 0
        top = self.view.add(Sprite(0, 0, image, alpha=128, alpha_palette=opacity, color_palette=colors))
        self.screen.update()
        self.assertEqual(self.frame.rows[3][4:7], [100, 150, 100])
        lower.x = 1
        self.screen.update()
        self.assertEqual(self.frame.rows[3][4:7], [0, 150, 150])
        top.alpha = 0
        self.screen.update()
        self.assertEqual(self.frame.rows[3][4:7], [0, 100, 100])
        top.alpha = 255
        top.alpha_palette = top.color_palette = None
        self.screen.update()
        self.assertEqual(self.frame.rows[3][4:7], [0, 1, 1])

    def test_image_swap_hide_and_detach_restore_background(self):
        sprite = self.view.add(Sprite(1, 2, Pixels(3, 1, 7)))
        self.screen.update()
        sprite.image = Pixels(1, 1, 8)
        self.screen.update()
        self.assertEqual(self.frame.rows[5][5:8], [8, 0, 0])
        sprite.image.rows[0][0] = 2
        sprite.invalidate()
        self.screen.update()
        self.assertEqual(self.frame.rows[5][5], 2)
        sprite.visible = False
        self.screen.update()
        self.assertEqual(self.frame.rows[5][5], 0)
        sprite.move_to(4, 2)
        self.assertFalse(self.screen.update())
        sprite.visible = True
        self.screen.update()
        self.assertEqual(self.frame.rows[5][8], 2)
        self.view.remove(sprite)
        self.screen.update()
        self.assertEqual(self.frame.rows[5][8], 0)
        sprite.x = 5
        self.assertFalse(self.screen.update())

    def test_tile_edit_is_clipped_and_preserves_sprites(self):
        tiles = TileMap([Pixels(4, 4, 20), Pixels(4, 4, 40)], [[0, 1, 0], [1, 0, 1]])
        self.view.tiles = tiles
        sprite = self.view.add(Sprite(9, 5, Pixels(1, 1, 50)))
        self.screen.update()
        self.assertEqual(self.frame.rows[8][11:15], [20, 40, 50, 9])
        tiles.set(1, 2, 0)
        self.assertEqual(tiles.get(1, 2), 0)
        self.screen.update()
        self.lcd.update.assert_called_once_with(self.frame, regions=[(12, 7, 2, 2)])
        self.assertEqual(self.frame.rows[8][11:15], [20, 20, 50, 9])
        sprite.x = 0
        self.screen.update()
        self.assertEqual(self.frame.rows[8][13], 20)
        self.view.tiles = None
        self.screen.update()
        self.assertEqual(self.frame.rows[8][13], 0)
        tiles.set(1, 2, 1)
        self.assertFalse(self.screen.update())

    def test_local_region_draw_and_damage_budget(self):
        view = self.page.add(GameView(10, 12, 80, 8, bg=1))
        self.screen.update()
        for i in range(17):
            view.add(Sprite(i * 4, 0, Pixels(1, 1, 8)))
        self.screen.update()
        self.lcd.update.assert_called_once_with(self.frame, regions=[(10, 12, 80, 8)])
        view.bg = 7
        view.draw_region(self.screen, (1, 0, 4, 1))
        self.assertEqual(self.frame.rows[12][10:16], [8, 7, 7, 7, 8, 1])

    def test_overlay_preserves_paint_order_and_uses_local_clip(self):
        class Overlay(Widget):
            def draw(self, screen):
                screen.frame.draw_rectangle(self.x, self.y, self.w, self.h, color=55, fill=True)

        layer = self.page.layer()
        layer.add(Overlay(6, 4, 3, 2))
        sprite = self.view.add(Sprite(1, 1, Pixels(2, 1, 22)))
        self.screen.update()
        self.assertEqual(self.frame.rows[4][5:9], [22, 55, 55, 55])
        with patch.object(self.view, "draw_region", wraps=self.view.draw_region) as draw:
            sprite.x = 2
            self.screen.update()
            draw.assert_called_once_with(self.screen, (1, 1, 4, 2))
        self.lcd.update.assert_called_once_with(self.frame, regions=[(5, 4, 3, 1)])
        self.assertEqual(self.frame.rows[4][5:9], [0, 55, 55, 55])
        layer.visible = False
        self.screen.update()
        self.assertEqual(self.frame.rows[4][5:9], [0, 22, 22, 0])

    def test_coordinates_ownership_and_collisions(self):
        a = self.view.add(Sprite(0, 0, Pixels(2, 2)))
        b = Sprite(2, 1, Pixels(2, 2))
        self.assertFalse(Collision.rect(a, b))
        b.x = 1
        self.assertTrue(Collision.rect(a, b))
        self.assertTrue(Collision.circle(0, 0, 2, 3, 4, 3))
        self.assertFalse(Collision.circle(0, 0, 2, 4, 4, 3))
        with self.assertRaises(ValueError):
            self.view.add(a)
        with self.assertRaises(ValueError):
            b.alpha = 256
        with self.assertRaises(ValueError):
            b.move_to(0.5, 1)
        with self.assertRaises(ValueError):
            TileMap([a.image, Pixels(1, 1)], [[0, 1]])
        with self.assertRaises(IndexError):
            TileMap([a.image], [[0]]).set(-1, 0, 0)
