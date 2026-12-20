# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import image

img = image.Image(160, 80, image.GRAYSCALE)
for i in range(8):
    img.draw_rectangle(i * 20, 0, 20, 80, color=i * 32, fill=True)
img.binary([(128, 255)])
print(img.get_pixel(70, 40), img.get_pixel(90, 40))
img.flush()
