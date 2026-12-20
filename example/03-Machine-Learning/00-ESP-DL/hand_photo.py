# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Supply a baseline JPEG and the Pico hand detector. Preview is optional.
import espdl
import image

path = "/flash/espdet_pico_224_224_hand.espdl"
det = espdl.ESPDet(path, score=0.5, nms=0.7)
try:
    img = image.load("/flash/hand.jpg")
    results = det.detect(img)
    print(results)
    for x, y, w, h, score, category in results:
        img.draw_rectangle(x, y, w, h, color=(255, 0, 0), thickness=2)
    img.flush()
finally:
    det.deinit()
