# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Check the LCD windows submitted by the standalone Z20 examples."""
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from modules.labplus import lpui

EXAMPLES = Path(__file__).resolve().parents[2] / "example/labplus"


class Z20DisplayTests(unittest.TestCase):
    def setUp(self):
        self.lcd = SimpleNamespace(write=Mock(), update=Mock(), width=lambda: 320, height=lambda: 240)
        image = SimpleNamespace(Image=lambda *args: Mock(), RGB565=2)
        buttons = SimpleNamespace(button_a=Mock(), button_b=Mock())
        self.enterContext(patch.dict(sys.modules, mpython=buttons, image=image, lpui=lpui,
                                     display=Mock(), audio=Mock()))

    def test_selection_moves_without_redrawing_the_unchanged_trend(self):
        screen = lpui.Screen(self.lcd)
        demo = runpy.run_path(str(EXAMPLES / "ui/z20_ui.py"))["Demo"](screen)
        screen.update()
        demo.advance()
        self.assertTrue(screen.update())
        self.assertEqual(demo.table.address, "B1")
        self.assertCountEqual(self.lcd.update.call_args.kwargs["regions"],
                              [(12, 5, 56, 27), (52, 39, 128, 50)])
        demo.down()
        self.assertTrue(screen.update())
        self.assertIn((166, 10, 36, 16), self.lcd.update.call_args.kwargs["regions"])
        self.assertEqual(self.lcd.write.call_count, 1)

    def player_view(self, count=2):
        self.clock = 0
        self.enterContext(patch("time.ticks_ms", lambda: self.clock, create=True))
        self.enterContext(patch("time.ticks_diff", lambda a, b: a - b, create=True))
        self.mod = runpy.run_path(str(EXAMPLES / "audio/z20_player.py"))
        self.audio = sys.modules["audio"]
        self.screen = lpui.Screen(self.lcd)
        with patch("os.listdir", return_value=[]):
            self.player = self.mod["Player"]()
        self.player.tracks = [("Track %d" % i, "/flash/music/%d.mp3" % i, 180000) for i in range(count)]
        self.view = self.mod["PlayerUI"](self.screen, self.player)
        self.screen.update(0)

    def refresh(self, now):
        self.clock = now
        self.view.sync()
        return self.screen.update(now)

    def test_player_submits_only_moving_parts_and_falls_back_to_write(self):
        self.player_view()
        self.audio.play.assert_not_called()
        self.assertFalse(self.refresh(50))
        self.player.state = "playing"
        self.refresh(60)
        self.player.elapsed = 120
        self.refresh(180)
        wave = self.view.wave
        self.lcd.update.assert_called_with(self.screen.frame, regions=[(wave.x, wave.y, wave.w, wave.h)])
        self.assertEqual(self.lcd.write.call_count, 1)
        del self.lcd.update
        self.player.elapsed = 1300
        self.refresh(1360)
        self.assertEqual(self.view.current.text, "00:01")
        self.assertEqual(self.lcd.write.call_count, 2)

    def test_volume_popup_restarts_on_repeat_and_dismisses(self):
        self.player_view()
        self.screen.page.dispatch("B", "hold")
        self.refresh(10)
        self.assertTrue(self.view.popup.visible)
        self.refresh(700)
        self.screen.page.dispatch("B", "repeat")
        self.refresh(710)
        self.assertEqual(self.view.popup.text, "音量 60")
        self.refresh(1100)
        self.assertTrue(self.view.popup.visible)
        self.refresh(1700)
        self.assertFalse(self.view.popup.visible)
        self.refresh(5000)
        self.screen.page.dispatch("A", "hold")
        self.refresh(5010)
        self.assertTrue(self.view.popup.visible)
        self.assertEqual(self.player.index, 0)
        self.assertEqual(self.lcd.write.call_count, 1)
        self.audio.play.assert_not_called()

    def test_chord_release_does_not_play_and_menu_can_select_and_cancel(self):
        self.player_view()
        a, b = Mock(), Mock()
        controls = self.mod["Controls"](a, b)
        for now, left, right in ((0, True, False), (30, True, False), (40, True, True),
                                 (70, True, True), (90, False, True), (120, False, False),
                                 (155, False, False)):
            self.clock = now
            a.is_pressed.return_value, b.is_pressed.return_value = left, right
            controls.poll(self.view)
        self.assertIsNotNone(self.view.menu)
        self.audio.play.assert_not_called()
        self.screen.page.dispatch("B", "click")
        self.screen.page.dispatch("A", "click")
        self.audio.play.assert_called_once_with("/flash/music/1.mp3")
        self.audio.set_volume.assert_called_once_with(50)
        self.assertIs(self.screen.page, self.view.page)
        self.refresh(160)
        self.assertLess(self.view.sleeve.alpha, 255)
        self.refresh(405)
        self.assertEqual(self.view.sleeve.alpha, 255)
        self.view.library_page()
        self.screen.page.dispatch("A", "hold")
        self.assertIs(self.screen.page, self.view.page)
        self.assertEqual(self.audio.play.call_count, 1)

    def test_touch_scrolled_row_and_layout_sizes(self):
        for w, h in ((320, 172), (320, 240), (240, 240), (480, 480), (480, 854), (800, 480), (1024, 600)):
            with self.subTest(width=w, height=h):
                self.lcd.width, self.lcd.height = lambda: w, lambda: h
                self.player_view(30)
                self.audio.reset_mock()
                plus = self.view.plus
                self.view.tap([(plus.x, plus.y)])
                self.view.tap([(plus.x, plus.y)])
                self.assertEqual(self.player.volume, 55)
                self.view.tap([])
                self.view.tap([(self.view.list_button.x, self.view.list_button.y)])
                menu = self.view.menu
                menu.selected = 29
                self.refresh(200)
                self.view.tap([])
                self.view.tap([(menu.x + 2, menu.y + 2)])
                self.assertEqual(self.player.index, 30 - menu.h // menu.row_height)
                self.assertIsNone(self.view.menu)
                self.audio.play.assert_called_once()
                self.refresh(300)

    def test_rescan_unknown_length_pause_and_resume(self):
        self.player_view(0)
        with patch("os.listdir", return_value=["test_track.MP3"]), patch("builtins.open", side_effect=OSError):
            self.view.toggle()
        self.refresh(10)
        self.assertEqual(self.view.title.text, "test track")
        self.assertEqual(self.view.total.text, "--:--")
        self.view.toggle()
        self.audio.player_status.return_value = 1
        self.player.poll()
        self.view.toggle()
        self.audio.pause.assert_called_once()
        self.audio.player_status.return_value = 2
        self.player.poll()
        self.view.toggle()
        self.audio.resume.assert_called_once()
        self.player.close()
        self.audio.player_deinit.assert_called_once()
