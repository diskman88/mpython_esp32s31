# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Exercise the Labplus UI with a simulated LCD and a wrapping button clock."""
import csv
import io
import runpy
import shutil
import subprocess
import tempfile
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from modules.labplus import lpui


class ScreenTests(unittest.TestCase):
    def setUp(self):
        self.lcd = SimpleNamespace(write=Mock(), deinit=Mock(), width=lambda: 320, height=lambda: 240)
        self.display = SimpleNamespace(Display=Mock(return_value=self.lcd), owner=lambda: None)
        self.image = SimpleNamespace(Image=Mock(side_effect=lambda w, h, fmt: Mock()), RGB565=2)
        self.enterContext(patch.dict(sys.modules, display=self.display, image=self.image))

    def test_shared_canvas_skips_extra_image_and_recovers_with_full_frame(self):
        frame = Mock()
        self.lcd._begin_paint = Mock()
        self.lcd.update = Mock(side_effect=OSError("transfer failed"))
        self.display._open_ui = Mock(return_value=(self.lcd, frame))
        page = lpui.Page()
        bar = page.add(lpui.ProgressBar(5, 5, 120, 10))
        with lpui.Screen(backlight=41) as screen:
            self.assertIs(screen.frame, frame)
            self.display._open_ui.assert_called_once_with(41)
            screen.show(page)
            screen.update()
            self.assertFalse(screen.update())
            self.lcd._begin_paint.assert_called_once()
            bar.value = 20
            with self.assertRaises(OSError):
                screen.update()
            screen.update()
            self.assertEqual(self.lcd.write.call_count, 2)
            self.assertEqual(self.lcd._begin_paint.call_count, 3)
            self.image.Image.assert_not_called()
        self.lcd.deinit.assert_called_once()

    def test_card_effects_use_native_renderer(self):
        with patch.object(lpui.core, "_native_box") as draw:
            screen = lpui.Screen(self.lcd)
            page = lpui.Page()
            page.add(lpui.Card(10, 20, 80, 50, lpui.MINT, 7, gradient=lpui.PANEL, alpha=190, shadow=4))
            screen.show(page)
            screen.update()
            draw.assert_called_with(screen.frame, 10, 20, 80, 50, lpui.MINT, 7, lpui.PANEL, 190, 4)
        with self.assertRaises(ValueError):
            lpui.Card(0, 0, 8, 20, shadow=4)

    def test_native_regions_blending_and_clipping(self):
        compiler = shutil.which("cc")
        if not compiler:
            self.skipTest("native C compiler unavailable")
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / "lpui"
            subprocess.run([compiler, "-std=c11", "-Wall", "-Wextra", "-Werror", "-Iplatform",
                            "tools/tests/lpui_host_test.c", "platform/lpui.c", "-lm", "-o", str(binary)],
                           cwd=root, check=True)
            subprocess.run([str(binary)], check=True)

    def test_dashboard_on_board_sizes(self):
        demo = Path(__file__).resolve().parents[2] / "example/labplus/ui/dashboard.py"
        with patch.dict(sys.modules, lpui=lpui):
            dashboard = runpy.run_path(str(demo))["dashboard"]
        for w, h in ((240, 240), (320, 172), (320, 240), (480, 480), (480, 854), (800, 480), (1024, 600)):
            with self.subTest(size=(w, h)):
                lcd = Mock()
                lcd.width.return_value, lcd.height.return_value = w, h
                with lpui.Screen(lcd) as screen:
                    bar = dashboard(screen)
                    self.assertTrue(screen.update())
                    lcd.write.assert_called_once()
                    self.assertFalse(screen.update())
                    bar.value = 50
                    self.assertTrue(screen.update())
                    lcd.update.assert_called_once_with(screen.frame, regions=[(bar.x, bar.y, bar.w, bar.h)])
                lcd.deinit.assert_not_called()

    def test_dashboard_native_effects_keep_progress_updates_local(self):
        demo = Path(__file__).resolve().parents[2] / "example/labplus/ui/dashboard.py"
        self.lcd.update = Mock()
        with patch.dict(sys.modules, lpui=lpui, _lpui=Mock()), patch.object(lpui.core, "_native_box") as draw:
            with lpui.Screen(self.lcd) as screen:
                bar = runpy.run_path(str(demo))["dashboard"](screen)
                screen.update()
                self.assertEqual(sum(c.args[-1] == 5 for c in draw.call_args_list), 2)
                draw.reset_mock()
                bar.value = 70
                screen.update()
                self.assertFalse(any(c.args[-1] == 5 for c in draw.call_args_list))
                self.lcd.update.assert_called_once()

    def test_grid_spans_and_bounds(self):
        with lpui.Screen(self.lcd) as screen:
            grid = screen.grid
            self.assertEqual(grid(3, 2, 0, 0, colspan=3, rowspan=2, margin=7, gap=3), (7, 7, 306, 226))
            self.assertEqual(grid(3, 1, 2, 0), (213, 0, 107, 240))
            for args in ((0, 1, 0, 0), (2, 1, 2, 0), (1, 1, 0, -1), (321, 1, 0, 0)):
                with self.assertRaises(ValueError):
                    grid(*args)

    def test_updates_reuse_the_frame_and_text_strip_and_skip_clean_widgets(self):
        screen = lpui.Screen(self.lcd)
        page = lpui.Page()
        caption = page.add(lpui.Label(10, 8, 45, 20, "超出范围的标题"))
        level = page.add(lpui.ProgressBar(0, 50, 120, 10))
        screen.show(page)
        self.lcd.write.assert_not_called()
        self.assertTrue(screen.update())
        frame = self.lcd.write.call_args.args[0]
        strip = frame.draw_image.call_args.args[0]
        frame.draw_image.assert_called_once_with(strip, 10, 8, roi=(0, 0, 45, 20))
        caption.text = "超出范围的标题"
        level.value = -10
        self.assertFalse(screen.update())
        self.assertEqual(self.lcd.write.call_count, 1)
        frame.reset_mock()
        caption.text = "音量"
        self.assertTrue(screen.update())
        frame.draw_image.assert_called_once_with(strip, 10, 8, roi=(0, 0, 45, 20))
        frame.draw_rounded_rectangle.assert_not_called()
        level.value = 55
        self.assertTrue(screen.update())
        self.assertIs(self.lcd.write.call_args.args[0], frame)
        self.assertEqual(self.image.Image.call_count, 2)
        self.assertFalse(screen.update())
        screen.deinit()
        self.lcd.deinit.assert_not_called()
        self.display.Display.assert_not_called()

    def test_hiding_overlapping_button_restores_the_widget_below(self):
        self.lcd.update = Mock()
        screen = lpui.Screen(self.lcd)
        page = lpui.Page()
        page.add(lpui.Label(5, 5, 100, 32, "标题"))
        click = Mock()
        button = page.add(lpui.Button(0, 0, 140, 40, "A", "确认", on_click=click))
        screen.show(page)
        screen.update()
        screen.frame.reset_mock()
        button.visible = False
        page.dispatch("A", "click")
        click.assert_not_called()
        self.assertTrue(screen.update())
        screen.frame.draw_image.assert_called_once()
        screen.frame.draw_rounded_rectangle.assert_not_called()
        self.lcd.update.assert_called_once_with(screen.frame, regions=[(0, 0, 140, 40)])
        self.assertEqual(self.lcd.write.call_count, 1)

    def test_page_switch_repaints_even_when_returning_to_a_clean_page(self):
        self.lcd.update = Mock()
        screen = lpui.Screen(self.lcd)
        first = lpui.Page()
        first.add(lpui.Label(10, 10, 120, 40, "首页"))
        screen.show(first)
        self.assertTrue(screen.update())
        frame = screen.frame
        original = frame.method_calls[:]
        self.assertTrue(original)
        screen.show(lpui.Page())
        self.assertTrue(screen.update())
        frame.reset_mock()
        screen.show(first)
        self.assertTrue(screen.update())
        self.assertEqual(frame.method_calls, original)
        self.lcd.update.assert_not_called()

    def test_native_updates_merge_neighbors_and_recover_with_full_write(self):
        self.lcd.update = Mock(side_effect=OSError("LCD busy"))
        screen = lpui.Screen(self.lcd)
        page = lpui.Page()
        icons = [page.add(lpui.Icon(x, y, "play")) for x, y in ((0, 0), (40, 0), (20, 0), (60, 20))]
        screen.show(page)
        screen.update()
        for icon in icons:
            icon.name = "pause"
        with self.assertRaises(OSError):
            screen.update()
        self.lcd.update.assert_called_once_with(screen.frame, regions=[(0, 0, 60, 20), (60, 20, 20, 20)])
        self.lcd.write.reset_mock()
        self.assertTrue(screen.update())
        self.assertFalse(screen.update())
        self.lcd.write.assert_called_once_with(screen.frame, fit=False)
        self.lcd.update.side_effect = None
        icons[0].name = "stop"
        self.assertTrue(screen.update())
        self.lcd.update.assert_called_with(screen.frame, regions=[(0, 0, 20, 20)])

    def test_region_count_and_area_fallback(self):
        self.lcd.update = Mock()
        screen = lpui.Screen(self.lcd)
        page = lpui.Page()
        icons = [page.add(lpui.Icon(i * 18, 0, "plus", 8)) for i in range(17)]
        bar = page.add(lpui.ProgressBar(0, 30, 320, 180))
        screen.show(page)
        screen.update()
        for icon in icons[:16]:
            icon.name = "minus"
        screen.update()
        self.assertEqual(len(self.lcd.update.call_args.kwargs["regions"]), 16)
        for icon in icons:
            icon.visible = False
        screen.update()
        bar.value = 50
        screen.update()
        self.assertEqual(self.lcd.update.call_count, 1)
        self.assertEqual(self.lcd.write.call_count, 3)

    def test_failed_write_is_retried(self):
        screen = lpui.Screen(self.lcd)
        page = lpui.Page()
        label = page.add(lpui.Label(0, 0, 120, 40, "暂停"))
        screen.show(page)
        screen.update()
        label.text = "继续"
        self.lcd.write.side_effect = [OSError("LCD busy"), None]
        with self.assertRaises(OSError):
            screen.update()
        self.assertTrue(screen.update())
        self.assertFalse(screen.update())
        self.assertEqual(self.lcd.write.call_count, 3)

    def test_dispatch_before_render_updates_the_selected_page(self):
        keys = Mock()
        keys.poll.side_effect = [None, ("B", "click"), None]
        screen = lpui.Screen(self.lcd, keys=keys)
        page = lpui.Page()
        slider = page.add(lpui.Slider(0, 0, 140, 24, value=10, step=5))
        page.add(lpui.Button(0, 50, 140, 40, "B", "增加", on_click=lambda: slider.adjust(1)))
        screen.show(page)
        self.assertTrue(screen.update())
        self.assertTrue(screen.update())
        self.assertEqual(slider.value, 15)
        self.assertFalse(screen.update())

    def test_release_owned_lcd_once_and_clean_up_failed_allocation(self):
        screen = lpui.Screen(backlight=55)
        self.display.Display.assert_called_once_with(backlight=55)
        screen.deinit()
        screen.deinit()
        self.lcd.deinit.assert_called_once_with()
        self.image.Image.side_effect = MemoryError
        with self.assertRaises(MemoryError):
            lpui.Screen()
        self.assertEqual(self.lcd.deinit.call_count, 2)

    def test_does_not_replace_the_current_display(self):
        self.display.owner = lambda: "display"
        with self.assertRaises(RuntimeError):
            lpui.Screen()
        self.display.Display.assert_not_called()

    def test_toggles_and_choices_only_redraw_on_change(self):
        screen = lpui.Screen(self.lcd)
        page = lpui.Page()
        switch = page.add(lpui.Switch(0, 0))
        check = page.add(lpui.CheckBox(60, 0, checked=True))
        items = ["低", "中", "高"]
        radio = page.add(lpui.RadioGroup(0, 30, 240, 30, items))
        menu = page.add(lpui.Menu(0, 70, 160, 64, items))
        screen.show(page)
        screen.update()
        for widget in (switch, check):
            widget.checked = widget.checked
            self.assertFalse(screen.update())
            widget.toggle()
            self.assertTrue(screen.update())
        self.assertEqual((switch.checked, check.checked), (True, False))
        for choice in (radio, menu):
            choice.move(-1)
            self.assertEqual(choice.item, "高")
            self.assertTrue(screen.update())
            choice.move(1)
            self.assertEqual(choice.selected, 0)
            self.assertTrue(screen.update())
            self.assertFalse(screen.update())
            with self.assertRaises(ValueError):
                choice.selected = len(items)

    def test_table_scrolls_both_axes_and_paints_only_visible_cells(self):
        self.lcd.update = Mock()
        screen = lpui.Screen(self.lcd)
        screen.text = Mock()
        page = lpui.Page()
        page.add(lpui.Badge(0, 0, 120, 28, "数据"))
        table = page.add(lpui.Table(0, 32, 160, 78, ["abc", "def", "ghi"]))
        screen.show(page)
        screen.update()
        screen.text.reset_mock()
        table.select(2, 2)
        self.assertEqual((table.address, table.value), ("C3", "i"))
        table.value = 42
        self.assertTrue(screen.update())
        self.lcd.update.assert_called_once_with(screen.frame, regions=[(0, 32, 160, 78)])
        self.assertEqual([c.args[4] for c in screen.text.call_args_list],
                         ["B", "C", "2", "e", "f", "3", "h", "42"])
        table.set_cell(2, 2, "42")
        self.assertFalse(screen.update())
        table.move(1, 1)
        self.assertEqual((table.address, table.value), ("A1", "a"))
        with self.assertRaises(IndexError):
            table.set_cell(-1, 0, "x")

    def test_table_repaints_only_edited_cells_and_changed_selection_headers(self):
        self.lcd.update = Mock()
        screen = lpui.Screen(self.lcd)
        screen.text = Mock()
        page = lpui.Page()
        table = page.add(lpui.Table(10, 15, 161, 78, ["abc", "def", "ghi"]))
        screen.show(page)
        screen.update()

        def check(labels, regions):
            screen.text.reset_mock()
            self.assertTrue(screen.update())
            self.assertCountEqual([c.args[4] for c in screen.text.call_args_list], labels)
            self.assertCountEqual(self.lcd.update.call_args.kwargs["regions"], regions)

        table.move(columns=1)
        check(["A", "B", "a", "b"], [(50, 15, 121, 52)])
        table.move(rows=1)
        check(["1", "2", "b", "e"], [(10, 41, 40, 52), (110, 41, 61, 52)])
        table.value = "x"
        table.value = "y"
        check(["y"], [(110, 67, 61, 26)])
        table.set_cell(2, 2, "offscreen")
        self.assertFalse(screen.update())
        table.select(2, 2)
        check(["B", "C", "2", "3", "y", "f", "h", "offscreen"], [(10, 15, 161, 78)])


class WidgetTests(unittest.TestCase):
    def test_sparkline_evicts_old_extrema_and_centers_constant_data(self):
        chart = lpui.Sparkline(2, 3, 11, 7, (100, 0, 5), capacity=3)
        screen = SimpleNamespace(frame=Mock())
        chart.push(10)
        chart.draw(screen)
        self.assertEqual([c.args for c in screen.frame.draw_line.call_args_list],
                         [(2, 9, 7, 6), (7, 6, 12, 3)])
        chart.push(10)
        chart.push(10)
        screen.frame.reset_mock()
        chart.draw(screen)
        self.assertEqual([c.args for c in screen.frame.draw_line.call_args_list],
                         [(2, 6, 7, 6), (7, 6, 12, 6)])

    def test_csv_load_and_write_preserve_quoted_text_and_empty_cells(self):
        table = lpui.Table(0, 0, 160, 78, [["old"]])
        table.load_csv(io.StringIO('\ufeff名称,编号\r\n"甲,乙",001,"a""b"\r\n"c\nd",0,'))
        rows = [["名称", "编号", ""], ["甲,乙", "001", 'a"b'], ["c\nd", "0", ""]]
        self.assertEqual(table.shape, (3, 3))
        output = io.StringIO()
        table.write_csv(output)
        output.seek(0)
        self.assertEqual(output.read(1), "\ufeff")
        self.assertEqual(list(csv.reader(output)), rows)
        output.seek(0)
        table.load_csv(output)
        self.assertEqual([[table.get_cell(r, c) for c in range(3)] for r in range(3)], rows)

    def test_bad_csv_keeps_current_sheet_and_selection(self):
        with self.assertRaises(ValueError):
            lpui.Table(0, 0, 160, 78, [[1], [2, 3]])
        table = lpui.Table(0, 0, 160, 78, [["old", "data"]])
        table.select(0, 1)
        for text in ("", 'a,"bad', "x" * 257, "x\n" * 257, "x," * 26 + "x",
                     ("x," * 16 + "x\n") * 241):
            with self.subTest(prefix=text[:12], size=len(text)):
                with self.assertRaises(ValueError):
                    table.load_csv(io.StringIO(text))
                self.assertEqual((table.shape, table.address, table.value), ((1, 2), "B1", "data"))

    def test_bar_and_slider_clamp_and_validate_bounds(self):
        for maximum in (5, 4):
            with self.assertRaises(ValueError):
                lpui.ProgressBar(0, 0, 100, 12, minimum=5, maximum=maximum)
        bar = lpui.ProgressBar(0, 0, 100, 12, value=200, minimum=-10, maximum=10)
        self.assertEqual(bar.value, 10)
        bar.value = -20
        self.assertEqual(bar.value, -10)
        slider = lpui.Slider(0, 0, 100, 24, value=50, step=5)
        for steps, expected in [(2, 60), (-1, 55), (-30, 0), (30, 100)]:
            slider.adjust(steps)
            self.assertEqual(slider.value, expected)

    def test_page_routes_each_gesture_to_one_button(self):
        page = lpui.Page()
        click, hold, repeat = Mock(), Mock(), Mock()
        page.add(lpui.Button(0, 0, 140, 40, "A", "播放", on_click=click))
        page.add(lpui.Button(160, 0, 140, 40, "B", "音量", on_hold=hold, on_repeat=repeat))
        with self.assertRaises(ValueError):
            page.add(lpui.Button(0, 50, 140, 40, "A", "暂停"))
        page.dispatch("A", "hold")
        page.dispatch("B", "click")
        page.dispatch("A", "click")
        page.dispatch("B", "hold")
        page.dispatch("B", "repeat")
        for handler in (click, hold, repeat):
            handler.assert_called_once_with()


class KeyTests(unittest.TestCase):
    def setUp(self):
        period = 1 << 30
        self.now = period - 100
        self.buttons = ""
        self.enterContext(patch.object(time, "ticks_ms", lambda: self.now % period, create=True))

        def ticks_diff(a, b):
            return (a - b + period // 2) % period - period // 2

        self.enterContext(patch.object(time, "ticks_diff", ticks_diff, create=True))
        a = SimpleNamespace(is_pressed=lambda: "A" in self.buttons)
        b = SimpleNamespace(is_pressed=lambda: "B" in self.buttons)
        self.keys = lpui.Keys(a, b)

    def poll(self, delta_ms, buttons, expected=None):
        self.now += delta_ms
        self.buttons = buttons
        self.assertEqual(self.keys.poll(), expected)

    def test_bounce_then_click_on_stable_release(self):
        self.poll(0, "A")
        self.poll(24, "")
        self.poll(30, "")
        self.poll(10, "B")
        self.poll(25, "B")
        self.poll(40, "")
        self.poll(24, "")
        self.poll(1, "", ("B", "click"))
        self.poll(100, "")

    def test_hold_and_repeat_across_ticks_wrap_do_not_click_on_release(self):
        self.poll(0, "A")
        self.poll(25, "A")
        self.poll(549, "A")
        self.poll(1, "A", ("A", "hold"))
        self.poll(159, "A")
        self.poll(1, "A", ("A", "repeat"))
        self.poll(20, "")
        self.poll(25, "")

    def test_chord_suppresses_both_keys_until_released(self):
        self.poll(0, "A")
        self.poll(25, "A")
        self.poll(10, "AB")
        self.poll(700, "B")
        self.poll(25, "B")
        self.poll(700, "B")
        self.poll(10, "")
        self.poll(25, "")
