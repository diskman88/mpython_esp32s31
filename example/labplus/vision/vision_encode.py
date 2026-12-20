# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import image

src = image.Image(160, 120, image.RGB565)
src.clear()
src.draw_circle(80, 60, 36, color=(255, 180, 0), fill=True)
jpeg = src.to_jpeg(quality=75, copy=True)
print("bytes", src.size(), jpeg.size())
img = image.load(jpeg.bytearray())
img.flush()
