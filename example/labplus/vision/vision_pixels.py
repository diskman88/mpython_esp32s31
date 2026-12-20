# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import image

src = image.Image(160, 120, image.RGB565)
src.clear()
src.draw_rectangle(20, 20, 40, 30, color=(255, 0, 0), fill=True)
print("pixel", src.get_pixel(25, 25))
img = src.copy(roi=(10, 10, 80, 60), x_scale=2, y_scale=2)
print("size", img.width(), img.height())
img.flush()
