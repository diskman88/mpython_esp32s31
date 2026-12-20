# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import image

img = image.Image(200, 120, image.RGB565)
img.clear()
red = (255, 0, 0)
img.draw_circle(50, 60, 25, color=red, fill=True)
img.draw_circle(150, 60, 25, color=(0, 255, 0), fill=True)
print("red LAB", image.rgb_to_lab(red))
for blob in img.find_blobs([(20, 90, 30, 127, 10, 127)], pixels_threshold=100):
    print(blob.cx(), blob.cy())
    img.draw_rectangle(blob.rect(), color=(255, 255, 255))
img.flush()
