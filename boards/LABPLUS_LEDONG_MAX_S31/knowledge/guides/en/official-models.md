# Espressif models and example index

The first column opens a native Espressif project or component. The last column opens a MicroPython example for the same task on this board. Model versions may differ. Native-only examples require ESP-IDF and C++.

## ESP-DL

This table covers ESP32-S31 and all-series entries in the [ESP-DL model zoo](https://github.com/espressif/esp-dl/blob/master/models/README.md). Check the installed peripherals and use the specific files required by the Python example.

| Official project | Task | Board Python example |
| --- | --- | --- |
| [Face detection](https://github.com/espressif/esp-dl/tree/master/examples/human_face_detect) | Face boxes only | [espdet_face](example:espdet_face) |
| [Face identification](https://github.com/espressif/esp-dl/tree/master/examples/human_face_recognition) | Enroll and compare identities | [Photo enrollment and matching](example:face_identity) · [Camera and LCD](example:face_identity_lcd) |
| [Hand detection](https://github.com/espressif/esp-dl/tree/master/examples/hand_detect) | Hand boxes | [pico_photo](example:pico_photo) |
| [Hand gestures](https://github.com/espressif/esp-dl/tree/master/examples/hand_gesture_recognition) | Classify a hand gesture | Native only |
| [Cat detection](https://github.com/espressif/esp-dl/tree/master/examples/cat_detect) | Set TASK to cat | [pico_photo](example:pico_photo) |
| [Dog detection](https://github.com/espressif/esp-dl/tree/master/examples/dog_detect) | Set TASK to dog | [pico_photo](example:pico_photo) |
| [Pedestrian detection](https://github.com/espressif/esp-dl/tree/master/examples/pedestrian_detect) | Pedestrian boxes | [pedestrian](example:pedestrian) |
| [Person ReID](https://github.com/espressif/esp-dl/tree/master/examples/person_reid) | Compare appearance across images | Native only |
| [ImageNet classification](https://github.com/espressif/esp-dl/tree/master/examples/mobilenetv2_cls) | Classify one object | [single_object](example:single_object) |
| [YOLO11n detection](https://github.com/espressif/esp-dl/tree/master/examples/yolo11_detect) | Locate COCO objects | [yolo_lcd](example:yolo_lcd) |
| [YOLO11n pose](https://github.com/espressif/esp-dl/tree/master/examples/yolo11_pose) | Body keypoints | [pose](example:pose) |
| [YOLO11n segmentation](https://github.com/espressif/esp-dl/tree/master/examples/yolo11_seg) | Pixel masks per object | Native only |
| [YOLO26 detection](https://github.com/espressif/esp-dl/tree/master/examples/yolo26_detect) | A different detection decoder | Native only |
| [Speaker verification](https://github.com/espressif/esp-dl/tree/master/examples/speaker_verification) | Compare two voices | Native only |
| [DOAnet](https://components.espressif.com/components/espressif/doanet) | Sound direction with four microphones | Native only |
| [Motion detection](https://github.com/espressif/esp-dl/tree/master/examples/motion_detect) | Compare frames without a neural network | Use image |
| [Color detection](https://github.com/espressif/esp-dl/tree/master/examples/color_detect) | Track colored regions without a neural network | Use image |

Motion and color detection are traditional image operations. See [frame differencing](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/example/02-Image-Processing/01-Image-Filters/difference.py) and [color blobs](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/example/02-Image-Processing/02-Color-Tracking/find_blobs.py).

The native zoo lists LTDETRv2 and [PP-OCRv6](https://github.com/espressif/esp-dl/tree/master/examples/pp_ocr_v6) for ESP32-P4. The separate ESP-VISION OCR script does not establish verification on S31. Try the ESP-VISION [two-photo NanoTrack V2 example](example:track_photos) for tracking.

## Read the native face recognition example

Compare the [Espressif C++ example](https://github.com/espressif/esp-dl/blob/6d3c4da1087d35916858dd0f9b3e9d6a85186e11/examples/human_face_recognition/main/app_main.cpp) and the [board Python example](example:face_identity). `espdl.FaceRecognizer` uses native ESP-DL detection, alignment and feature processing with templates in RAM. The upstream example uses a file database.

- Use two different photos of one consenting person for enrollment and testing, and another consenting subject to check false matches.
- Detect faces with `HumanFaceDetect`. The recognition component uses the detection result to extract features.
- Use `HumanFaceRecognizer` and `enroll()` to store features. Keep a separate mapping of IDs to names.
- Apply `recognize()` to the test photo. Check the ID and similarity. Display unknown for unreliable matches. A detection category cannot identify a person.
- The official example clears its demo database. Isolate test data from real registrations.

The [recognition component](https://components.espressif.com/components/espressif/human_face_recognition) offers MFN and MBF feature models. These cannot replace ESPDet Pico Face in a detector.

## TensorFlow Lite Micro

[Espressif TFLite Micro](https://github.com/espressif/esp-tflite-micro) lists these three examples. Micro Speech needs audio capture and feature extraction before inference.

| Official project | Task | Board Python example |
| --- | --- | --- |
| [Hello World](https://github.com/espressif/esp-tflite-micro/tree/master/examples/hello_world) | Sine prediction | [tf_curve](example:tf_curve) |
| [Person detection](https://github.com/espressif/esp-tflite-micro/tree/master/examples/person_detection) | Classify person presence | [tf_person](example:tf_person) |
| [Micro Speech](https://github.com/espressif/esp-tflite-micro/tree/master/examples/micro_speech) | Classify keywords with audio preprocessing | Native only |
