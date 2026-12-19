# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31 with LVGL. Press Ctrl-C to release the camera and LCD.
import time
import lvgl as lv
import lvgl_port
import sensor


def run():
    sensor.reset()
    try:
        sensor.set_pixformat(sensor.RGB565)
        sensor.set_framesize(sensor.QVGA)
        sensor.skip_frames(time=500)
        width, height = sensor.width(), sensor.height()
        # Keep the RGB565 buffer alive until the canvas is destroyed.
        pixels = bytearray(width * height * 2)
        lvgl_port.init()
        try:
            root = lv.screen_active()
            preview = lv.canvas(root)
            preview.set_buffer(pixels, width, height, lv.COLOR_FORMAT.RGB565)
            preview.align(lv.ALIGN.CENTER, 0, 0)
            title = lv.label(root)
            title.set_text("Camera  |  %d x %d" % (width, height))
            title.align(lv.ALIGN.CENTER, 0, -height // 2 - 32)
            while True:
                img = sensor.snapshot(pixels)
                img.draw_cross(width // 2, height // 2, color=(0, 255, 0), size=12)
                preview.invalidate()
                time.sleep_ms(30)
        finally:
            lvgl_port.deinit()
    finally:
        sensor.shutdown()


if __name__ == "__main__":
    run()
