# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import image

img = image.Image(160, 100, image.GRAYSCALE)
for x, gray in ((0, 40), (80, 200)):
    img.draw_rectangle(x, 0, 80, 100, color=gray, fill=True)
    print("ROI", x, img.get_statistics(roi=(x, 0, 80, 100)).mean())
stats = img.get_histogram().get_statistics()
print("mean", stats.mean(), "min", stats.min(), "max", stats.max())
img.flush()
