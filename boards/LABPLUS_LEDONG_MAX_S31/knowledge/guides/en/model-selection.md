# Learn inference with a photo and a number

How can a board find a hand in a photo? What can a model predict from a single number? Both experiments work without a camera. Run each once before adding a loop.

## 1. What happens during inference?

A model can learn from photos with hand locations marked on them. Training saves what it learns in a file. The board loads this file, takes a new photo and estimates where the hand is. This calculation is called inference.

The same photo can answer different questions. “Is anyone here?” calls for classification scores. “Where are the people?” calls for detection boxes. Scores alone give no coordinates to draw.

ESP-DL runs `.espdl` files and provides ready-to-use image tasks. TensorFlow Lite Micro runs `.tflite` files using a general interface for numerical inputs and outputs. If you already have a model, check its format. Otherwise, start with the result you need.

## 2. How to organize the program

- Load the model once. Make sure the file on the device matches the path in your code.
- Prepare the input. This may mean resizing a photo or converting a number.
- Run the model to obtain boxes, scores or a prediction.
- Interpret the result. Draw a box or convert a number back to a readable value.
- Release the model with `deinit()` in `finally` so cleanup also happens on errors.

For live applications, repeat only the middle three steps. Keep loading and cleanup outside the loop. First, run each experiment once.

## 3. ESP-DL — Find a hand in a photo

### Models and examples

Select a model to find its files or an example to read the implementation. For your first experiment, try the hand photo below.

| Goal | Model or instructions | Example |
| --- | --- | --- |
| Face boxes | [ESPDet Pico Face](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/models/espdet/pico/face/espdet_pico_224_224_face.espdl) | [Face boxes](example:espdet_face) |
| Face identification | [MSR](https://github.com/espressif/esp-dl/blob/6d3c4da1087d35916858dd0f9b3e9d6a85186e11/models/human_face_detect/models/p4/human_face_detect_msr_s8_v1.espdl) + [MNP](https://github.com/espressif/esp-dl/blob/6d3c4da1087d35916858dd0f9b3e9d6a85186e11/models/human_face_detect/models/p4/human_face_detect_mnp_s8_v1.espdl) + [MFN](https://github.com/espressif/esp-dl/blob/6d3c4da1087d35916858dd0f9b3e9d6a85186e11/models/human_face_recognition/models/p4/human_face_feat_mfn_s8_v1.espdl) | [Photo enrollment and matching](example:face_identity) · [Camera and LCD](example:face_identity_lcd) |
| Hand boxes | [ESPDet Pico Hand](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/models/espdet/pico/hand/espdet_pico_224_224_hand.espdl) | Photo below |
| Cat | [ESPDet Pico Cat](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/models/espdet/pico/cat/espdet_pico_224_224_cat.espdl) | [Photo · cat](example:pico_photo) |
| Dog | [ESPDet Pico Dog](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/models/espdet/pico/dog/espdet_pico_224_224_dog.espdl) | [Photo · dog](example:pico_photo) |
| Cat and dog | [ESPDet Pico Cat Dog](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/models/espdet/pico/cat_dog/espdet_pico_224_224_cat_dog.espdl) | [Photo · cat_dog](example:pico_photo) |
| Hardhat | [ESPDet Pico Hardhat](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/models/espdet/pico/hardhat/espdet_pico_320_320_hardhat.espdl) | [Photo · hardhat](example:pico_photo) |
| Pedestrian boxes | [PicoDet](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/models/pedestrian_detect/pedestrian_detect_pico.espdl) | [Pedestrians](example:pedestrian) |
| Object boxes | [YOLO11n COCO](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/models/espdet/yolo11n/espdet_yolo11n_160_160_coco.espdl) | [LCD boxes](example:yolo_lcd) |
| 17 body keypoints | [YOLO11n Pose](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/models/espdet/yolo11n-pose/espdet_yolo11n_pose_160_160_coco.espdl) | [Body pose](example:pose) |
| Single-object label | [MobileNetV2](https://github.com/espressif/esp-dl/blob/master/models/imagenet_cls/README.md) | [Class label](example:single_object) |
| Track a region | [NanoTrack V2](https://github.com/espressif/esp-vision/tree/c3c00044786555017b0c0d57af4e90ddc0912b16/models/nanotrack_v2) | [Track two photos](example:track_photos) |

In the photo example, set TASK to the listed name. Supply just the chosen model and photo.jpg. With `espdet_pico_224_224_cat_dog.espdl`, class 0 is cat and 1 is dog. See [decoding detections in Python](example:espdl_raw) to understand the box coordinates.

Obtain MobileNetV2 weights separately. Tracking uses three models. See the official model index for models verified only on other chips.

### Face detection versus face recognition

Face detection answers “Where are the faces?” With the Face model, `espdl.ESPDet` returns boxes, scores and class IDs. Every face shares one class. A class ID cannot identify a person.

To find out who is in the picture, try the [photo example](example:face_identity). Check `hasattr(espdl, "FaceRecognizer")` first. If false, update the firmware for identification. The face box example remains useful on detection-only builds.

- Download the three raw files linked above for MSR, MNP and MFN. Keep their names in `/flash/` (1,486,416 bytes total). S31 uses the `p4` S8 v1 exports. Prefer MFN on this board. The alternative [MBF](https://github.com/espressif/esp-dl/blob/6d3c4da1087d35916858dd0f9b3e9d6a85186e11/models/human_face_recognition/models/p4/human_face_feat_mbf_s8_v1.espdl) needs a contiguous 3,522,832 bytes for its file alone and has not been verified on this board.
- With permission, put `alice.jpg` and `bob.jpg` in `/flash/`, each showing one person facing the camera. Use a different photo for `query.jpg`. Try 320×240 baseline JPEG files. `image.load()` decodes them into RGB565.
- `faces.enroll(img, 1)` registers ID 1. Use ID 2 for the second person. Each enrollment image must contain exactly one detected face. MSR proposes boxes, MNP locates five landmarks and MFN extracts a feature vector from the aligned face. Enrollment stores that vector without retraining.
- `faces.recognize(img)` compares each face with the enrolled vectors by cosine similarity. An empty list means no detection. Each result is `(x, y, w, h, person_id, similarity)`. An empty gallery or a score below 0.5 by default gives `None` for the ID. Try an unenrolled third person to check the Unknown result. Similarity is not a probability.
- Inspect `faces.ids()` and remove ID 2 with `faces.delete(2)`. Use up to 16 unique IDs from 1 to 65535. Delete before replacing. Re-enroll after `deinit()` or restart. Removing templates leaves the uploaded photos intact.

If loading fails with `MemoryError`, check RAM separately from file storage. MFN alone needs 1,295,200 contiguous bytes for its weights, plus working memory and image buffers. Load models before large images and display buffers. Before reloading, call `faces.deinit()`, drop unused image references (for example `del img`), then call `gc.collect()`. Reuse the recognizer across frames.

With a camera, run the [live example](example:face_identity_lcd). Load and enroll once, then capture a frame, call `recognize` once and draw before displaying it. C++ handles detection, alignment, feature extraction and matching. There is no liveness detection. Photos can match, so avoid relying on this alone for access control.

See the [Espressif C++ example](https://github.com/espressif/esp-dl/blob/6d3c4da1087d35916858dd0f9b3e9d6a85186e11/examples/human_face_recognition/main/app_main.cpp) for the underlying workflow.

### Prepare a photo

Download the original file from the [hand model page](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/models/espdet/pico/hand/espdet_pico_224_224_hand.espdl) and keep its name. Save a clear photo of a full hand as a baseline JPEG called `hand.jpg`. Try 320×240 pixels. Copy both files to `/flash/`.

### Run and read the program

```example
hand_photo
```

- `ESPDet(...)` selects a detector. `score=0.5` filters low scores and `nms=0.7` controls suppression of overlapping boxes. Keep both settings for the first run.
- `image.load()` reads a photo. `det.detect(img)` prepares the image and returns a list of detections.
- `draw_rectangle()` uses the first four numbers to draw a box. `img.flush()` offers the image for host preview. You can read the printed results without a preview.

### Check the result

For example, `[(40, 25, 90, 110, 0.92, 0)]` describes one box at x=40 and y=25, 90 pixels wide and 110 high. The last two values are the score and class ID. These values illustrate the format.

Try a photo without hands. An empty list `[]` means no match passed filtering. To go live, first check camera capture. Replace photo loading with `sensor.snapshot()` and repeat capture, detection and drawing.

## 4. TFLite — Predict a number from a number

### What can it do?

Two examples are available. `sine.tflite` predicts a continuous value from a single input. This is regression. `person_detect.tflite` classifies a 96×96 grayscale image and returns scores for no person and person present. Use `espdl.PedestrianDetect` above if you need boxes.

Custom sensor or sound classifiers require compatible operators and the same input preparation used in training.

### Models and examples

| Goal | Model or instructions | Example |
| --- | --- | --- |
| Predict a number | [Sine MLP](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/models/tflite/sine/sine.tflite) | Experiment below or [plot](example:tf_curve) |
| Person present? | [MobileNet](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/models/tflite/person_detect/person_detect.tflite) | [Person or no person](example:tf_person) |

Both use `tflite.Model.predict()`. Sine needs one number. Person classification needs a sequence of grayscale pixels. When changing models, check both input preparation and output interpretation.

### How numbers enter and leave the model

Download the original file from the [sine model page](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/models/tflite/sine/sine.tflite) and copy it to `/flash/sine.tflite`. This model learned a sine curve. An input of 1.57 should produce a result near 1.

The model stores values as small integers. Converting 1.57 to an integer using the model's scale and zero point is quantization. Converting the prediction back is dequantization. Read those parameters for each model.

### Run and read the program

```example
tf_sine
```

- `input_shape` describes how many values the model expects and how to arrange them. Here `(1, 1)` means one number per prediction. Type `"b"` means a signed 8-bit integer from −128 through 127.
- `fill` converts the input and writes the buffer. `predict([fill])` invokes the writer and runs inference.
- `raw` is the predicted integer. Use the output zero point and scale to convert it back to a decimal value.

### Change the input

Set `x` to 1.57, 3.14 and 4.71 in turn. Expect predictions close to 1, 0 and −1. Small errors are normal. An image model needs many pixels in a specified order, so it needs a different input writer.

## 5. What to try next

With a camera, use TFLite to check whether a person is present, then use ESP-DL to locate pedestrians in the same scene. Compare the scores with the coordinates you need to draw boxes.

For `ENOENT`, check filenames and paths. For memory errors, release previous models and displays. Test inference alone before adding live output.
