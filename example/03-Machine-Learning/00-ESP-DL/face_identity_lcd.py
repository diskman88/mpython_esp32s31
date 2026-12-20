# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

# Use consenting subjects with one face per enrollment photo. Requires a camera.
import display
import espdl
import image
import sensor

ROOT = "/flash/"
faces = espdl.FaceRecognizer(
    ROOT + "human_face_detect_msr_s8_v1.espdl",
    ROOT + "human_face_detect_mnp_s8_v1.espdl",
    ROOT + "human_face_feat_mfn_s8_v1.espdl",
    threshold=0.5,
)
lcd = None
camera_ready = False
try:
    faces.enroll(image.load(ROOT + "alice.jpg"), 1)
    faces.enroll(image.load(ROOT + "bob.jpg"), 2)
    names = {1: "Alice", 2: "Bob"}
    sensor.reset()
    camera_ready = True
    sensor.set_pixformat(sensor.RGB565)
    sensor.set_framesize(sensor.QVGA)
    sensor.skip_frames(time=1000)
    lcd = display.Display()
    while True:
        img = sensor.snapshot()
        for x, y, w, h, person_id, similarity in faces.recognize(img):
            color = (0, 255, 0) if person_id is not None else (255, 128, 0)
            img.draw_rectangle(x, y, w, h, color=color, thickness=2)
            label = "%s %.2f" % (names.get(person_id, "Unknown"), similarity)
            img.draw_string(x, max(0, y - 12), label, color=color)
        lcd.write(img, fit=True)
finally:
    faces.deinit()
    if camera_ready:
        sensor.shutdown()
    if lcd is not None:
        lcd.deinit()
