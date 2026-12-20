# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

import image

img = image.Image(240, 240, image.RGB565)
img.draw_rectangle(0, 0, 240, 240, color=(255, 255, 255), fill=True)
img.draw_qrcode(30, 30, "labplus-42", scale=6)
print([code.payload() for code in img.find_qrcodes()])
img.flush()
