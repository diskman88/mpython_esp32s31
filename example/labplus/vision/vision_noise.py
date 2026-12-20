# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import image

img = image.Image(160, 100, image.GRAYSCALE)
img.clear()
img.draw_rectangle(45, 20, 70, 60, color=255, fill=True)
for x in range(10, 150, 10):
    img.set_pixel(x, 10, 255)
print("before", img.get_pixel(10, 10))
img.median(1)
print("after", img.get_pixel(10, 10))
img.flush()
