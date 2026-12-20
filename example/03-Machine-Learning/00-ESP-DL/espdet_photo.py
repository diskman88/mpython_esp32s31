# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Copy only the selected model and a baseline JPEG to /flash.
import espdl
import image

TASK = "cat_dog"
MODELS = {
    "cat": ("espdet_pico_224_224_cat.espdl", ("cat",)),
    "dog": ("espdet_pico_224_224_dog.espdl", ("dog",)),
    "cat_dog": ("espdet_pico_224_224_cat_dog.espdl", ("cat", "dog")),
    "face": ("espdet_pico_224_224_face.espdl", ("face",)),
    "hand": ("espdet_pico_224_224_hand.espdl", ("hand",)),
    "hardhat": ("espdet_pico_320_320_hardhat.espdl", ("helmet",)),
}

filename, labels = MODELS[TASK]
detector = espdl.ESPDet("/flash/" + filename, score=0.5, nms=0.7)
try:
    img = image.load("/flash/photo.jpg")
    results = detector.detect(img)
    print("Detections:", len(results))
    for x, y, w, h, score, category in results:
        label = labels[category]
        print(label, score, (x, y, w, h))
        img.draw_rectangle(x, y, w, h, color=(0, 255, 0), thickness=2)
        img.draw_string(x, max(0, y - 12), label, color=(0, 255, 0))
    img.flush()
finally:
    detector.deinit()
