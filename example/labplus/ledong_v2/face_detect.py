# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0
"""Ledong V2: continuous offline face detection. Press B to stop."""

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


def show(canvas, frame, faces, fps):
    # Draw in sensor coordinates, then scale the entire overlay to 224 x 168.
    best = 0
    for x, y, w, h, score, category in faces:
        best = max(best, score)
        frame.draw_rectangle(x, y, w, h, color=GREEN, thickness=3)
        frame.draw_string(x, max(0, y - 12), "%d%%" % (100 * score), color=GREEN)
    canvas.draw_image(frame, 0, 2, x_scale=0.7, y_scale=0.7)
    canvas.draw_rectangle(224, 0, 96, 172, color=(8, 21, 40), fill=True)
    canvas.draw_string_utf8(232, 7, "人脸检测", color=CYAN)
    canvas.draw_string_utf8(242, 42, "%d 人" % len(faces), color=GREEN if faces else WHITE)
    canvas.draw_string_utf8(242, 75, "%d%%" % (100 * best) if faces else "等待中", color=WHITE)
    canvas.draw_string(242, 112, "%.1f FPS" % fps, color=CYAN)
    canvas.draw_string_utf8(239, 137, "B 退出", color=WHITE)


def main():
    detector = espdl.ESPDet(MODEL, score=SCORE, nms=0.7)
    lcd = None
    ready = False
    try:
        sensor.reset()
        ready = True
        sensor.set_pixformat(sensor.RGB565)
        sensor.set_framesize(sensor.QVGA)
        lcd = display.Display()
        canvas = image.Image(lcd.width(), lcd.height(), image.RGB565)
        canvas.clear()
        sensor.skip_frames(time=500)
        last = time.ticks_ms()
        while not button_b.is_pressed():
            frame = sensor.snapshot()
            faces = detector.detect(frame)
            now = time.ticks_ms()
            fps = 1000 / max(1, time.ticks_diff(now, last))
            last = now
            show(canvas, frame, faces, fps)
            lcd.write(canvas, fit=False)
    finally:
        try:
            if ready:
                sensor.shutdown()
        finally:
            try:
                if lcd is not None:
                    lcd.deinit()
            finally:
                detector.deinit()


main()
