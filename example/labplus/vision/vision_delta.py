# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import image

previous = image.Image(160, 100, image.GRAYSCALE)
previous.clear()
img = previous.copy()
previous.draw_rectangle(10, 30, 30, 30, color=200, fill=True)
img.draw_rectangle(90, 30, 30, 30, color=200, fill=True)
img.difference(previous)
for region in img.find_blobs([(80, 255)], pixels_threshold=30, area_threshold=30):
    print(region.rect())
img.flush()
