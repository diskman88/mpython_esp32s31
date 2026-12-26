# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0
"""Ledong V2: live preview with background ESPDet inference. Hold B to exit."""

import _thread
import display
import espdl
import image
import sensor
import time
from mpython import button_b

MODEL = "/flash/models/espdet/pico/face/espdet_pico_224_224_face.espdl"
SCORE = 0.50
GREEN = (44, 255, 152)
CYAN = (70, 219, 255)
WHITE = (235, 244, 255)


class Detection:
    def __init__(self):
        # snapshot() reuses camera memory. Only the worker reads this separate
        # copy, and the preview skips submissions while the worker is busy.
        self.input = image.Image(160, 120, image.RGB565)
        self.lock = _thread.allocate_lock()
        self.busy = False
        self.stop = False
        self.done = False
        self.detector = None
        self.error = None
        self.result = ((), 0, 0)

    def update(self, frame):
        with self.lock:
            if self.error is not None:
                raise self.error
            if not self.busy:
                self.input.draw_image(frame, 0, 0)
                self.busy = True
            return self.result

    def run(self):
        last = time.ticks_ms()
        try:
            while not self.stop:
                with self.lock:
                    ready = self.busy
                if not ready:
                    time.sleep_ms(5)
                    continue
                faces = self.detector.detect(self.input)
                now = time.ticks_ms()
                rate = 1000 / max(1, time.ticks_diff(now, last))
                with self.lock:
                    self.result = (faces, now, rate)
                    self.busy = False
                last = now
        except BaseException as exc:
            self.error = exc
        finally:
            self.done = True


def show(canvas, frame, result, fps):
    faces, stamp, rate = result
    if time.ticks_diff(time.ticks_ms(), stamp) > 1000:
        faces = ()
        rate = 0
    best = 0
    for x, y, w, h, score, category in faces:
        best = max(best, score)
        frame.draw_rectangle(x, y, w, h, color=GREEN, thickness=2)
        frame.draw_string(x, max(0, y - 12), "%d%%" % (100 * score), color=GREEN)
    canvas.draw_image(frame, 0, 2, x_scale=1.4, y_scale=1.4)
    canvas.draw_rectangle(224, 0, 96, 172, color=(8, 21, 40), fill=True)
    canvas.draw_string_utf8(232, 6, "人脸检测", color=CYAN)
    canvas.draw_string_utf8(242, 36, "%d 人" % len(faces), color=GREEN if faces else WHITE)
    canvas.draw_string_utf8(242, 63, "%d%%" % (100 * best) if faces else "等待中", color=WHITE)
    canvas.draw_string(235, 98, "LCD %.1f" % fps, color=CYAN)
    canvas.draw_string(235, 116, "AI  %.1f" % rate, color=GREEN)
    canvas.draw_string_utf8(239, 139, "B 退出", color=WHITE)


def preview(lcd):
    canvas = image.Image(lcd.width(), lcd.height(), image.RGB565)
    canvas.clear()
    worker = Detection()
    # Reserve the thread stack before ESP-DL allocates its internal RAM.
    previous = _thread.stack_size(12288)
    try:
        _thread.start_new_thread(worker.run, ())
    finally:
        _thread.stack_size(previous)
    try:
        worker.detector = espdl.ESPDet(MODEL, score=SCORE, nms=0.7)
        start = time.ticks_ms()
        count = fps = 0
        while not button_b.is_pressed():
            frame = sensor.snapshot()
            show(canvas, frame, worker.update(frame), fps)
            lcd.write(canvas, fit=False)
            count += 1
            now = time.ticks_ms()
            elapsed = time.ticks_diff(now, start)
            if elapsed >= 1000:
                fps = count * 1000 / elapsed
                count = 0
                start = now
            time.sleep_ms(2)
    finally:
        worker.stop = True
        while not worker.done:
            time.sleep_ms(10)
        if worker.detector is not None:
            worker.detector.deinit()


def main():
    lcd = display.Display()
    try:
        sensor.reset()
        try:
            sensor.set_pixformat(sensor.RGB565)
            sensor.set_framesize(sensor.QQVGA)
            sensor.skip_frames(time=500)
            preview(lcd)
        finally:
            sensor.shutdown()
    finally:
        lcd.deinit()


main()
