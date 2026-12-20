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
        for item in img.find_barcodes():
            img.draw_rectangle(item.rect(), color=255, thickness=2)
            print(item.type(), item.payload())
        img.flush()
        time.sleep_ms(30)
finally:
    sensor.shutdown()
