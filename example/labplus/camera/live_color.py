# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import sensor
import time

sensor.reset()
try:
    sensor.set_pixformat(sensor.RGB565)
    sensor.set_framesize(sensor.QVGA)
    sensor.skip_frames(time=1000)
    while True:
        img = sensor.snapshot()
        for blob in img.find_blobs([(20, 90, 30, 127, 10, 127)], pixels_threshold=100):
            img.draw_rectangle(blob.rect(), color=(255, 255, 255))
            print(blob.cx(), blob.cy())
        img.flush()
        time.sleep_ms(30)
finally:
    sensor.shutdown()
