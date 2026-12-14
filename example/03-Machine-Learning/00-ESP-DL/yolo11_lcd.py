# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Show YOLO11 detections on a board with a camera and display.

Copy the COCO model to MODEL before running. The filesystem must have room
for the model and the board must have sufficient memory for inference.
"""

import display
import espdl
import sensor
import time


MODEL = "/flash/espdet_yolo11n_160_160_coco.espdl"

# COCO class order used by the bundled YOLO11n model.
LABELS = (
    "person", "bicycle", "car", "motorcycle", "airplane", "bus", "train", "truck", "boat", "traffic light",
    "fire hydrant", "stop sign", "parking meter", "bench", "bird", "cat", "dog", "horse", "sheep", "cow",
    "elephant", "bear", "zebra", "giraffe", "backpack", "umbrella", "handbag", "tie", "suitcase", "frisbee",
    "skis", "snowboard", "sports ball", "kite", "baseball bat", "baseball glove", "skateboard", "surfboard", "tennis racket", "bottle",
    "wine glass", "cup", "fork", "knife", "spoon", "bowl", "banana", "apple", "sandwich", "orange",
    "broccoli", "carrot", "hot dog", "pizza", "donut", "cake", "chair", "couch", "potted plant", "bed",
    "dining table", "toilet", "tv", "laptop", "mouse", "remote", "keyboard", "cell phone", "microwave", "oven",
    "toaster", "sink", "refrigerator", "book", "clock", "vase", "scissors", "teddy bear", "hair drier", "toothbrush",
)

lcd = None
det = None
try:
    lcd = display.Display(backlight=100)
    sensor.reset()
    sensor.set_pixformat(sensor.RGB565)
    sensor.set_framesize(sensor.QVGA)
    sensor.skip_frames(time=1000)
    det = espdl.YOLO11(MODEL, score=0.35, nms=0.7, topk=5)
    frame_no = 0
    while True:
        frame = sensor.snapshot()
        start = time.ticks_ms()
        results = det.detect(frame)
        elapsed = time.ticks_diff(time.ticks_ms(), start)
        for x, y, w, h, score, category in results:
            label = LABELS[category] if 0 <= category < len(LABELS) else str(category)
            frame.draw_rectangle(x, y, w, h, color=(255, 0, 0), thickness=2)
            frame.draw_string(x, max(0, y - 12), "%s %.2f" % (label, score), color=(255, 0, 0))
            print("DETECTION", label, score, (x, y, w, h))
        frame_no += 1
        frame.draw_string(2, 2, "YOLO #%d %dms" % (frame_no, elapsed), color=(0, 255, 0))
        lcd.write(frame, fit=True)
        frame.flush()
finally:
    if det is not None:
        det.deinit()
    sensor.shutdown()
    if lcd is not None:
        lcd.deinit()
