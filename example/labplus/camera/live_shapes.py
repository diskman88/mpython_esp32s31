# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import sensor
import time

sensor.reset()
try:
    sensor.set_pixformat(sensor.GRAYSCALE)
    sensor.set_framesize(sensor.QVGA)
    sensor.skip_frames(time=1000)
    while True:
        img = sensor.snapshot()
        lines = img.find_lines(threshold=1400)
        circles = img.find_circles(threshold=2500, r_min=8, r_max=80, r_step=4)
        for line in lines:
            img.draw_line(line.line(), color=255, thickness=2)
        for circle in circles:
            img.draw_circle(circle.x(), circle.y(), circle.r(), color=255, thickness=2)
        print(len(lines), len(circles))
        img.flush()
        time.sleep_ms(30)
finally:
    sensor.shutdown()
