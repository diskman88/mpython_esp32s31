# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: draw on each camera frame, then present it with screen.
from mpython import screen, screen_deinit
import sensor
import time

camera_ready = False
try:
    sensor.reset()
    camera_ready = True
    sensor.set_pixformat(sensor.RGB565)
    sensor.set_framesize(sensor.QVGA)
    sensor.skip_frames(time=1000)

    # Center the QVGA camera image on the display without scaling it.
    x = max(0, (screen.lcd_width - sensor.width()) // 2)
    y = max(0, (screen.lcd_height - sensor.height()) // 2)
    screen.clear(0x0000)

    while True:
        img = sensor.snapshot()
        width, height = img.width(), img.height()
        img.draw_rectangle(0, 0, width, 32, color=(0, 0, 0), fill=True)
        img.draw_string_utf8(8, 4, "摄像头实时画面", color=(255, 255, 255))
        img.draw_rectangle(0, 0, width, height, color=(0, 255, 0), thickness=2)
        img.draw_cross(width // 2, height // 2, color=(255, 0, 0), size=12)
        screen.draw_image(img, x, y)
        screen.show()
        time.sleep_ms(20)
finally:
    try:
        if camera_ready:
            sensor.shutdown()
    finally:
        screen_deinit()
