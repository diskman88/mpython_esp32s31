# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0
"""Exercise the Z20 arcade example with LPUI's real scheduler and collision logic."""

import importlib.util
from pathlib import Path
import sys
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]


class StarportTests(unittest.TestCase):
    def setUp(self):
        self.image = SimpleNamespace(
            GRAYSCALE=1, RGB565=2,
            Image=Mock(side_effect=lambda w, h, fmt: Mock(width=lambda: w, height=lambda: h)),
        )
        buttons = SimpleNamespace(button_a=Mock(), button_b=Mock())
        self.enterContext(patch.dict(sys.modules, image=self.image, mpython=buttons))
        self.enterContext(patch.object(sys, "path", [str(ROOT / "modules/labplus")] + sys.path))
        self.enterContext(patch.object(time, "ticks_diff", lambda now, last: now - last, create=True))
        spec = importlib.util.spec_from_file_location("z20_game", ROOT / "example/labplus/ui/z20_game.py")
        self.demo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.demo)
        self.lcd = SimpleNamespace(width=lambda: 320, height=lambda: 240, write=Mock(), update=Mock())
        self.screen = self.enterContext(self.demo.ui.Screen(self.lcd))
        self.game = self.demo.Game(self.screen)
        self.screen.update(0)

    def key(self, key):
        self.game.page.dispatch(key, "click")

    def test_exhaust_animation_stops_and_resumes_with_play(self):
        initial = self.game.ship.image
        self.key("B")
        self.screen.update(160)
        pulse = self.game.ship.image
        self.assertIsNot(pulse, initial)
        self.key("B")
        self.screen.update(320)
        self.assertIs(self.game.ship.image, pulse)
        self.assertFalse(self.screen.update(480))
        self.key("B")
        self.screen.update(640)
        self.assertIs(self.game.ship.image, initial)

    def test_pausing_and_slow_frames_never_replay_missed_steps(self):
        gate = self.game.gates[0][0]
        start = gate.x
        self.assertFalse(self.screen.update(400))
        self.key("B")
        self.screen.update(400)
        self.assertFalse(self.game.banner.visible)
        self.assertFalse(self.screen.update(439))
        self.assertTrue(self.screen.update(440))
        distance = start - gate.x
        self.assertGreater(distance, 0)
        self.assertEqual(self.lcd.write.call_count, 1)
        self.assertTrue(self.lcd.update.called)
        self.screen.update(4440)
        self.assertEqual(start - gate.x, 2 * distance)
        self.key("B")
        self.screen.update(4480)
        self.assertTrue(self.game.banner.visible)
        self.assertFalse(self.screen.update(8480))
        self.assertEqual(start - gate.x, 2 * distance)
        self.key("B")
        self.screen.update(8520)
        self.assertEqual(start - gate.x, 3 * distance)

    def fly(self, safe):
        """Steer through whole gates with the public A/B actions."""
        self.key("B")
        for _ in range(2000):
            star, mine = min(self.game.gates, key=lambda pair: pair[0].x)
            self.assertEqual(star.x, mine.x)
            self.assertNotEqual(star.y, mine.y)
            target = star if safe else mine
            if self.game.ship.y + self.game.ship.h // 2 != target.y + target.h // 2:
                self.key("A")
            self.game.step()
            if self.game.state != "play":
                return
        self.fail("round failed to finish")

    def test_flawless_round_and_restart_reuse_artwork(self):
        allocations = self.image.Image.call_count
        self.fly(True)
        self.assertEqual(self.game.state, "won")
        self.assertEqual(self.game.stars, self.demo.GOAL)
        self.assertEqual(self.game.lives, 3)
        self.key("B")
        self.assertEqual((self.game.state, self.game.stars), ("play", 0))
        self.assertEqual(self.image.Image.call_count, allocations)

    def test_three_misses_end_round_and_reset_restores_hearts(self):
        self.fly(False)
        self.assertEqual((self.game.state, self.game.stars, self.game.lives), ("lost", 0, 0))
        self.assertTrue(all(heart.alpha < 255 for heart in self.game.hearts))
        self.game.step()
        self.assertEqual(self.game.lives, 0)
        self.key("A")
        self.assertEqual((self.game.state, self.game.lives), ("ready", 3))
        self.assertTrue(all(heart.alpha == 255 for heart in self.game.hearts))
