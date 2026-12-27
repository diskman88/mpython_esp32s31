# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0
"""Check LPUI scheduling, frame changes and layer invalidation."""
import sys
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from modules.labplus import lpui as ui
from modules.labplus.lpui.animation import Animation, Timer


class AnimationTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(sys.modules, image=SimpleNamespace(Image=Mock(), RGB565=2)))
        self.enterContext(patch.object(time, "ticks_diff", lambda a, b: (a - b + 512) % 1024 - 512, create=True))
        self.lcd = Mock(width=lambda: 320, height=lambda: 240)
        self.screen = ui.Screen(self.lcd)
        self.page = ui.Page()
        self.screen.show(self.page)

    def test_timer_wrap_skips_backlog_and_freezes_off_page(self):
        fired = Mock()
        timer = self.page.schedule(Timer(40, fired))
        self.assertTrue(self.screen.update(1000))
        self.assertFalse(self.screen.update(15))
        fired.assert_not_called()
        self.assertFalse(self.screen.update(16))
        self.assertFalse(self.screen.update(177))
        self.assertEqual(fired.call_count, 2)
        timer.pause()
        self.screen.update(300)
        timer.resume()
        self.screen.show(ui.Page())
        self.screen.update(370)
        self.screen.show(self.page)
        self.screen.update(700)
        self.screen.update(738)
        self.assertEqual(fired.call_count, 2)
        self.screen.update(739)
        self.assertEqual(fired.call_count, 3)
        self.page.unschedule(timer)
        self.assertFalse(self.screen.update(900))
        self.assertEqual(fired.call_count, 3)

    def test_keyframe_updates_only_when_integer_value_changes(self):
        bar = self.page.add(ui.ProgressBar(2, 3, 40, 8, maximum=10))
        log = []

        def change(level):
            log.append(level)
            bar.value = level

        task = self.page.schedule(ui.Animation(10, 0, 100, change))
        self.screen.update(0)
        self.assertFalse(self.screen.update(9))
        self.assertTrue(self.screen.update(20))
        self.assertTrue(self.screen.update(110))
        self.assertEqual(log, [10, 8, 0])
        self.assertTrue(task.finished)
        self.lcd.update.assert_called_with(self.screen.frame, regions=[(2, 3, 40, 8)])
        task.restart()
        self.assertFalse(self.screen.update(115))
        self.page.schedule(task)
        with self.assertRaises(ValueError):
            self.page.schedule(task)

    def test_frame_sequences_and_validation(self):
        drawn = []
        animation = Animation.frames(("a", "b", "c"), 30, drawn.append)
        for elapsed in (0, 29, 1, 75, 45):
            animation.advance(elapsed)
        self.assertEqual(drawn, ["a", "b", "a", "c"])
        once = Animation.frames(("a", "b"), 20, drawn.append, repeat=False)
        once.advance(1234)
        self.assertEqual(drawn[-1], "b")
        self.assertTrue(once.finished)
        for frames, interval in (([], 5), ([0], 0), ([1], -1)):
            with self.assertRaises(ValueError):
                Animation.frames(frames, interval, drawn.append)
        with self.assertRaises(ValueError):
            Timer(0, drawn.clear)

    def test_callback_can_cancel_next_task_or_switch_pages(self):
        next_page = ui.Page()
        never = Timer(10, self.fail)
        self.page.schedule(Timer(10, lambda: self.page.unschedule(never), repeat=False))
        self.page.schedule(never)
        self.page.schedule(Timer(10, lambda: self.screen.show(next_page), repeat=False))
        self.page.schedule(Timer(10, self.fail))
        self.screen.update(0)
        self.assertTrue(self.screen.update(10))
        self.assertIs(self.screen.page, next_page)
        self.assertEqual(self.lcd.write.call_count, 2)

    def test_hide_layer_restores_lower_widgets_and_suspends_input(self):
        layer = self.page.layer()
        clicked = Mock()
        button = layer.add(ui.Button(2, 5, 110, 35, "A", "OK", clicked))
        below = self.page.add(ui.Label(4, 6, 90, 24, "under"))
        self.screen.update(0)
        with patch.object(below, "draw") as draw:
            layer.visible = False
            self.assertTrue(self.screen.update(50))
            draw.assert_called_once()
        self.lcd.update.assert_called_once_with(self.screen.frame, regions=[(2, 5, 110, 35)])
        self.page.dispatch("A", "click")
        clicked.assert_not_called()
        layer.visible = True
        self.screen.update(60)
        self.page.dispatch("A", "click")
        clicked.assert_called_once()
        self.assertTrue(button.visible)
        with self.assertRaises(ValueError):
            self.page.add(button)
