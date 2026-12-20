# Choosing and running models on Ledong Max

[中文](ML_ZH.md) · [Firmware guide](README.md) · [espdl reference](../../docs/en/api-reference/espdl.rst) · [tflite reference](../../docs/en/api-reference/tflite.rst)

Both runtimes support offline inference. Train, convert and quantize on a computer. Choose the desired output, then check the export format and decoder. Both runtimes can be present in one firmware build. Load only the models the application needs. Renaming a file cannot convert it. Network names such as MobileNet and YOLO alone do not determine the runtime.

## Task coverage

Paths below are relative to [models/](../../models). Find scripts in [00-ESP-DL](../../example/03-Machine-Learning/00-ESP-DL) and [01-TFLite](../../example/03-Machine-Learning/01-TFLite). These are repository assets and APIs. Measure RAM, speed and accuracy separately for each model on the target board.

| Output | Asset | Python entry | Example and limits |
| --- | --- | --- | --- |
| Hand, face, cat, dog, cat/dog or hardhat boxes | `espdet/pico/{hand,face,cat,dog,cat_dog,hardhat}/` | `espdl.ESPDet(path).detect(img)` | `espdet_pico.py` defaults to face. Select matching weights. Input is 224×224 or 320×320 for hardhats. No identity or gesture recognition. |
| Face enrollment and identification | [MSR](https://github.com/espressif/esp-dl/blob/6d3c4da1087d35916858dd0f9b3e9d6a85186e11/models/human_face_detect/models/p4/human_face_detect_msr_s8_v1.espdl) + [MNP](https://github.com/espressif/esp-dl/blob/6d3c4da1087d35916858dd0f9b3e9d6a85186e11/models/human_face_detect/models/p4/human_face_detect_mnp_s8_v1.espdl) + [MFN](https://github.com/espressif/esp-dl/blob/6d3c4da1087d35916858dd0f9b3e9d6a85186e11/models/human_face_recognition/models/p4/human_face_feat_mfn_s8_v1.espdl) | `espdl.FaceRecognizer(msr, mnp, feature)` | [face_identity.py](../../example/03-Machine-Learning/00-ESP-DL/face_identity.py) · [face_identity_lcd.py](../../example/03-Machine-Learning/00-ESP-DL/face_identity_lcd.py) |
| Pedestrian boxes | `pedestrian_detect/pedestrian_detect_pico.espdl` | `espdl.PedestrianDetect(path).detect(img)` | `pedestrian_detect.py` uses the PicoDet decoder. |
| Multiple objects, boxes and class IDs | `espdet/yolo11n/espdet_yolo11n_160_160_coco.espdl` | `espdl.YOLO11(path).detect(img)` | `yolo11.py`, `yolo11_lcd.py`. Use COCO 80 label order. |
| Body pose | `espdet/yolo11n-pose/espdet_yolo11n_pose_160_160_coco.espdl` | `espdl.YOLO11nPose(path).detect(img)` | `yolo11n_pose.py` returns boxes and 17 body keypoints. |
| Track a selected object | All three models under `nanotrack_v2/` | `espdl.NanoTrack(template, search, head)` | Use `nanotrack_photos.py` for Ledong Max. The P4 button example `nanotrack.py` calls `init(img, roi)` then `track(img)`. No class label. |
| Read text | Detector, recognizer and `pp_ocr_v6_charset.dat` under `pp_ocr_v6/` | Two `espdl.Model` instances and Python decoding | `pp_ocr_v6.py` uses a 736×736 detector. Check memory and button wiring. |
| Classify one centered object | Supply compatible `imagenet_cls_mobilenetv2_s8_v1.espdl` separately | `espdl.ImageNetCls(path, topk=1, score=0.0).classify(img)` | `imagenet_cls.py`, `imagenet_cls_lcd.py`. Label and score only. |
| Presence of a person | `tflite/person_detect/person_detect.tflite` | `tflite.Model(path).predict([fill])` | `person_detection.py`. MobileNet, 96×96 grayscale. Two scores, no location or count. |
| Scalar regression | `tflite/sine/sine.tflite` | `tflite.Model(path).predict([fill])` | `sine.py` approximates sine with INT8 input and output. No camera required. |

## Run a model

1. Check `import espdl, tflite` on the board. Ledong Max has no SD card. Use the board example archive and copy each asset to its specified path under `/flash`. Check wiring and paths when adapting upstream examples that use `/sdcard`. Compare `os.stat(path)[6]` with the host file size. Switching compatible weights usually requires no firmware change. JSON is catalog metadata. OCR needs its character table.
2. Try [sine.tflite](../../models/tflite/sine/sine.tflite) first. This writer is specific to the 2488-byte INT8 scalar model. An input of 1.57 should return roughly 1. The arena reported by `ram` excludes the model file, image buffers and other allocations.

   [View the complete example · sine_once.py](../../example/03-Machine-Learning/01-TFLite/sine_once.py)

3. Supply the [hand model](../../models/espdet/pico/hand/espdet_pico_224_224_hand.espdl) and a baseline JPEG. Each result is `(x, y, w, h, score, category)`. An empty list means no candidate passed filtering. `flush()` offers a host preview. For exclusive local LCD output call `write(img)` on a `display.Display()` and release it in `finally`.

   [View the complete example · hand_photo.py](../../example/03-Machine-Learning/00-ESP-DL/hand_photo.py)

4. For a camera, follow `espdet_pico.py`. Call `sensor.reset()`, `sensor.set_pixformat(sensor.RGB565)` and `sensor.set_framesize(sensor.QVGA)` before the loop. Replace `image.load()` with `sensor.snapshot()` inside it. Load once and release in `finally`. Use a canvas if LVGL owns the LCD. Measure capture, inference and display separately with `time.ticks_ms()` and `time.ticks_diff()`. A longer interval between inferences leaves time to preview frames. Each inference still blocks the VM.

## Custom models and source map

| Source | ESP-DL | TensorFlow Lite Micro |
| --- | --- | --- |
| [IDF 6.1 dependencies](../../overlay/component_yml/release6.1/idf_component.yml) | `espressif/esp-dl` 3.3.13 | `espressif/esp-tflite-micro` 1.3.7 |
| [Build entry](../../micropython.cmake) | [py_espdl.cpp](../../modules/py_espdl.cpp) and [nanotrack.cpp](../../platform/nanotrack.cpp) | [py_tflite.cpp](../../modules/py_tflite.cpp), check `MicroMutableOpResolver` and `Add...` registrations |
| Signatures | [espdl.pyi](../../stubs/espdl.pyi) | [tflite.pyi](../../stubs/tflite.pyi) |
| General API | Inspect `espdl.Model(path)` with `inputs()` and `outputs()`. `predict(img)` gives named raw tensors. | `tflite.Model(path)` takes one `ulab` array or writer per input. `predict([input])` returns raw arrays or a callback result. |

- For image models, quantize ONNX with ESP-PPQ for `esp32s31` using representative samples. Verify operators, RGB order, mean, standard deviation, letterboxing, output layout and labels. Reuse a matching task decoder or follow `espdet_pico_python.py` to decode and map coordinates. `espdl.load_model(path, profile=True)` loads and releases the model for inspection.
- For time series, audio classification, sensor regression or custom image classifiers, supply compatible TFLite weights, sampling windows, normalization, features and labels. Inspect `input_shape`, `input_dtype`, `input_scale`, `input_zero_point` and corresponding outputs. For per-tensor quantization clamp `round(x / scale) + zero_point` to the dtype range. Decode with `(q - zero_point) * scale`. Use floating tensors directly. `"b"`, `"B"` and `"f"` denote int8, uint8 and float32.
- Compare fixed inputs against a PC baseline. For `ENOENT` check paths. For load errors check format, operators, version and contiguous memory. For inaccurate results check preprocessing and decoding. File size alone cannot predict peak RAM. QR, barcodes and color thresholds use `image` directly. Speech recognition through `audio` and ESP-SR has its own model pipeline.

## Official references

- [ESP-VISION · AI inference](https://docs.espressif.com/projects/esp-vision/en/latest/esp32s31/concepts/ai-inference.html) · [Adding a model](https://docs.espressif.com/projects/esp-vision/en/latest/esp32s31/how-to/add-model.html) · [espdl API](https://docs.espressif.com/projects/esp-vision/en/latest/esp32s31/api-reference/espdl.html)
- [ESP-DL](https://github.com/espressif/esp-dl) · [ESP-PPQ](https://docs.espressif.com/projects/esp-dl/en/latest/tutorials/how_to_quantize_model.html) · [ImageNet models](https://github.com/espressif/esp-dl/blob/master/models/imagenet_cls/README.md)
- [Espressif esp-tflite-micro](https://github.com/espressif/esp-tflite-micro) · [Google LiteRT for Microcontrollers](https://ai.google.dev/edge/litert/microcontrollers/overview)
