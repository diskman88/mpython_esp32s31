# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0
"""Exercise LPUI image composition without loading camera or display hardware."""
import gc
from pathlib import Path
import runpy
import sys
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
import weakref

from modules.labplus import lpui
from modules.labplus.lpui import camera, graphics
from modules.labplus.lpui.camera import CameraView
from modules.labplus.lpui.graphics import Canvas, ImageView


class Surface:
    """Record native blit geometry without keeping a reference to the source."""

    def __init__(self, w, h, fmt=2):
        self.w, self.h, self.fmt = w, h, fmt
        self.blits = []
        self.value = None

    def width(self):
        return self.w

    def height(self):
        return self.h

    def format(self):
        return self.fmt

    def draw_rectangle(self, x, y, w, h, *, color, fill):
        self.value = color

    def draw_image(self, source, x, y, *, roi, x_scale=1, y_scale=1):
        sx, sy, sw, sh = roi
        w, h = int(sw * x_scale), int(sh * y_scale)
        assert 0 <= sx < sx + sw <= source.w and 0 <= sy < sy + sh <= source.h
        assert 0 <= x < x + w <= self.w and 0 <= y < y + h <= self.h
        self.blits.append((x, y, w, h, roi))
        self.value = source.value


class GraphicsTests(unittest.TestCase):
    def setUp(self):
        self.image = SimpleNamespace(Image=Mock(side_effect=Surface), RGB565=2)
        self.enterContext(patch.dict(sys.modules, image=self.image))
        self.enterContext(patch.object(time, "ticks_diff", lambda a, b: (a - b + 512) % 1024 - 512, create=True))
        self.lcd = SimpleNamespace(width=lambda: 160, height=lambda: 120, write=Mock(), update=Mock())
        self.screen = lpui.Screen(self.lcd)
        self.page = lpui.Page()
        self.screen.show(self.page)

    def test_canvas_clips_damage_and_reuses_native_surface(self):
        canvas = self.page.add(Canvas(8, 12, 40, 30))
        self.assertEqual(self.image.Image.call_count, 1)
        surface = canvas.image
        self.screen.update()
        canvas.invalidate((40, 0, 4, 30))
        self.assertFalse(self.screen.update())
        canvas.invalidate((-2, 3, 8, 4))
        canvas.invalidate((6, 3, 5, 4))
        self.screen.update()
        self.assertEqual(self.screen.frame.blits[-1], (8, 15, 11, 4, (0, 3, 11, 4)))
        self.lcd.update.assert_called_once_with(self.screen.frame, regions=[(8, 15, 11, 4)])
        canvas.clear(123)
        self.screen.update()
        self.assertIs(canvas.image, surface)
        self.assertEqual(self.screen.frame.value, 123)
        self.assertEqual(self.image.Image.call_count, 2)
        # Too many disjoint edits trigger a single complete canvas blit.
        for i in range(17):
            canvas.invalidate((4 * (i % 8), 4 * (i // 8), 1, 1))
        self.screen.update()
        self.assertEqual(self.screen.frame.blits[-1], (8, 12, 40, 30, (0, 0, 40, 30)))

    def test_image_fit_crop_and_bounds(self):
        src = Surface(80, 40)
        view = self.page.add(ImageView(10, 5, 40, 40, src))
        self.screen.update()
        self.assertEqual(self.screen.frame.blits[-1], (10, 15, 40, 20, (0, 0, 80, 40)))
        view.fit = "cover"
        self.screen.update()
        self.assertEqual(self.screen.frame.blits[-1], (10, 5, 40, 40, (20, 0, 40, 40)))
        view.fit = "stretch"
        view.roi = [6, 4, 10, 20]
        self.screen.update()
        self.assertEqual(self.screen.frame.blits[-1], (10, 5, 40, 40, (6, 4, 10, 20)))
        with self.assertRaises(ValueError):
            view.image = Surface(8, 8)
        with self.assertRaises(ValueError):
            view.roi = (5, 5, 80, 40)
        with self.assertRaises(ValueError):
            view.fit = "unknown"
        self.assertIs(view.image, src)
        self.assertFalse(self.screen.update())

    def test_camera_pause_overlap_wraparound_and_borrowed_frame(self):
        borrowed = []

        def snapshot():
            frame = Surface(32, 24)
            borrowed.append(weakref.ref(frame))
            frame.value = len(borrowed)
            return frame

        view = self.page.add(CameraView(10, 5, 64, 48, snapshot, interval=100))
        overlay = self.page.layer().add(Canvas(20, 15, 10, 8))
        self.screen.update(1000)
        gc.collect()
        self.assertIsNone(borrowed[0]())
        self.assertFalse(self.screen.update(75))
        self.assertTrue(self.screen.update(76))
        self.assertEqual(view.frames, 2)
        view.pause()
        overlay.visible = False
        self.screen.update(200)
        self.assertEqual(self.screen.frame.blits[-1], (20, 15, 10, 8, (10, 10, 10, 8)))
        self.assertEqual(self.screen.frame.value, 2)
        self.assertFalse(self.screen.update(320))
        view.resume()
        self.screen.update(321)
        view.visible = False
        self.screen.update(430)
        self.assertEqual(view.frames, 3)
        self.assertEqual(self.image.Image.call_count, 3)

    def test_noninteger_scale_reaches_the_last_pixel(self):
        self.page.add(ImageView(4, 8, 61, 61, Surface(7, 7)))
        self.screen.update()
        self.assertEqual(self.screen.frame.blits[-1], (4, 8, 61, 61, (0, 0, 7, 7)))

    def test_camera_rejects_wrong_format_before_caching_pixels(self):
        view = self.page.add(CameraView(0, 0, 40, 30, lambda: Surface(40, 30, 1)))
        with self.assertRaises(ValueError):
            self.screen.update(0)
        self.assertEqual((view.frames, self.image.Image.call_count), (0, 1))
        self.lcd.write.assert_not_called()

    def test_dashboard_single_tap_actions_and_shutdown(self):
        path = Path(__file__).resolve().parents[2] / "example/labplus/ui/camera_dashboard.py"
        lcd = Mock(width=lambda: 480, height=lambda: 854)
        display = SimpleNamespace(owner=lambda: None, Display=lambda **kw: lcd)
        sensor = Mock(RGB565=2, QVGA=1, width=lambda: 320, height=lambda: 240)
        sensor.get_hmirror.return_value = sensor.get_vflip.return_value = False
        sensor.snapshot.return_value = Surface(320, 240)
        touch = Mock()
        touch.read.side_effect = [(), ((32, 570),), ((32, 570),), (), ((32, 650),), (),
                                  ((90, 750),), (), ((90, 750),), (), ((340, 750),)]
        drivers = {"display": display, "sensor": sensor, "lcd_touch": SimpleNamespace(Touch=lambda: touch),
                   "lpui": lpui, "lpui.camera": camera, "lpui.graphics": graphics}
        with patch.dict(sys.modules, drivers), patch.object(time, "sleep_ms", create=True), \
                patch.object(time, "ticks_ms", return_value=1, create=True):
            self.image.Image.side_effect = lambda *args: Mock()
            runpy.run_path(str(path), run_name="__main__")
        sensor.set_hmirror.assert_called_once_with(True)
        sensor.set_vflip.assert_called_once_with(True)
        self.assertEqual(sensor.snapshot.call_count, 2)
        sensor.shutdown.assert_called_once()
        touch.deinit.assert_called_once()
        lcd.deinit.assert_called_once()
