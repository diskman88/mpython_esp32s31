# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Use two equally sized baseline JPEGs. Start with the target centered.
import espdl
import image

tracker = espdl.NanoTrack(
    "/flash/template_deploy.espdl",
    "/flash/search_deploy.espdl",
    "/flash/head_deploy.espdl",
)
try:
    first = image.load("/flash/first.jpg")
    w, h = first.width(), first.height()
    side = min(w, h) // 3
    roi = ((w - side) // 2, (h - side) // 2, side, side)
    # Initialize before drawing so that the border is not part of the template.
    tracker.init(first, roi)
    print("Initial box:", roi)
    del first

    second = image.load("/flash/second.jpg")
    if (second.width(), second.height()) != (w, h):
        raise ValueError("Use two photos of the same size")
    result = tracker.track(second, threshold=0.5)
    print("Tracked box and score:", result)
    if result is not None:
        x, y, width, height, score = result
        second.draw_rectangle(x, y, width, height, color=(0, 255, 0), thickness=2)
    second.flush()
finally:
    tracker.deinit()
