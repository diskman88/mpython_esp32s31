# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import image
import time

stream = image.ImageIO((80, 60, image.GRAYSCALE), 3)
try:
    img = image.Image(80, 60, image.GRAYSCALE)
    for x in (5, 25, 45):
        img.clear()
        img.draw_rectangle(x, 20, 15, 15, color=255, fill=True)
        stream.write(img)
    stream.seek(0)
    for _ in range(3):
        frame = stream.read(False, loop=False, pause=False)
        print(frame.get_pixel(10, 25))
        frame.flush()
        time.sleep_ms(300)
finally:
    stream.close()
