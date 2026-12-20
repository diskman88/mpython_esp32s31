# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import image

img = image.Image(120, 90, image.GRAYSCALE)
img.clear()
img.draw_rectangle(40, 20, 40, 40, color=255, fill=True)
img.set_pixel(10, 10, 255)
img.erode(1)
img.dilate(1)
print("point", img.get_pixel(10, 10), "center", img.get_pixel(60, 40))
img.flush()
