# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

# Use consenting subjects and a different baseline JPEG for the query.
import espdl
import image

ROOT = "/flash/"
faces = espdl.FaceRecognizer(
    ROOT + "human_face_detect_msr_s8_v1.espdl",
    ROOT + "human_face_detect_mnp_s8_v1.espdl",
    ROOT + "human_face_feat_mfn_s8_v1.espdl",
    threshold=0.5,
)
try:
    faces.enroll(image.load(ROOT + "alice.jpg"), 1)
    faces.enroll(image.load(ROOT + "bob.jpg"), 2)
    print("Enrolled:", faces.ids())
    results = faces.recognize(image.load(ROOT + "query.jpg"))
    if not results:
        print("No face")
    names = {1: "Alice", 2: "Bob"}
    for x, y, w, h, person_id, similarity in results:
        print(names.get(person_id, "Unknown"), similarity, (x, y, w, h))
    faces.delete(2)
    print("Remaining:", faces.ids())
finally:
    faces.deinit()
