# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import image
import sensor
import time

sensor.reset()
try:
    sensor.set_pixformat(sensor.GRAYSCALE)
    sensor.set_framesize(sensor.QQVGA)
    sensor.skip_frames(time=1000)
    while True:
        img = sensor.snapshot()
        for tag in img.find_apriltags(families=image.TAG36H11, pose=False):
            img.draw_rectangle(tag.rect, color=255, thickness=2)
            print(tag.name, tag.id)
        img.flush()
        time.sleep_ms(30)
finally:
    sensor.shutdown()
