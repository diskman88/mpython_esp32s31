espdl -- Model Inference
========================

:link_to_translation:`zh_CN:[中文]`

The ``espdl`` module runs ESP-DL ``.espdl`` models on captured images. It provides task-specific wrappers for object detection (:py:class:`PedestrianDetect`, :py:class:`ESPDet`, :py:class:`YOLO11`), pose estimation (:py:class:`YOLO11nPose`), image classification (:py:class:`ImageNetCls`), and single-object tracking (:py:class:`NanoTrack`), plus :py:class:`Model` for exposing raw ESP-DL output tensors to Python.

For ESP-DL versions with compile-time operator stripping, the firmware retains the complete operator set so models loaded from device storage are not restricted to operators requested by bundled components. Model format, target compatibility, available memory and application partition size still apply.

Face identification on Ledong Max
----------------------------------------

Ledong Max builds with ``ESP_VISION_ENABLE_FACE_RECOGNITION`` expose ``espdl.FaceRecognizer``. Upload the raw `MSR <https://github.com/espressif/esp-dl/blob/6d3c4da1087d35916858dd0f9b3e9d6a85186e11/models/human_face_detect/models/p4/human_face_detect_msr_s8_v1.espdl>`__, `MNP <https://github.com/espressif/esp-dl/blob/6d3c4da1087d35916858dd0f9b3e9d6a85186e11/models/human_face_detect/models/p4/human_face_detect_mnp_s8_v1.espdl>`__ and `MFN <https://github.com/espressif/esp-dl/blob/6d3c4da1087d35916858dd0f9b3e9d6a85186e11/models/human_face_recognition/models/p4/human_face_feat_mfn_s8_v1.espdl>`__ files to ``/flash/``. Construction checks the p4/S31 S8 v1 contents in this order. The third slot also accepts `MBF <https://github.com/espressif/esp-dl/blob/6d3c4da1087d35916858dd0f9b3e9d6a85186e11/models/human_face_recognition/models/p4/human_face_feat_mbf_s8_v1.espdl>`__. Prefer MFN on this board. The MFN and MBF files need 1,295,200 and 3,522,832 contiguous bytes respectively, plus inference workspace. Load before allocating large images or display buffers. For boxes alone use ``ESPDet``.

With consent, prepare two single-face baseline JPEGs and a separate query. Load and enroll outside the loop. One ``recognize`` call per frame runs native two-stage detection, five-point alignment, feature extraction and cosine matching. No detection gives an empty list. Unmatched faces have ID ``None`` and an empty gallery gives score 0. The threshold defaults to 0.5. Similarity is not a probability. There is no liveness detection. Enroll up to 16 IDs in 1..65535. Duplicate IDs or enrollment images with zero or multiple faces raise ``ValueError``. Delete before replacing. Releasing the recognizer or rebooting clears RAM templates and leaves source photos intact.

.. literalinclude:: ../../../example/03-Machine-Learning/00-ESP-DL/face_identity.py
   :language: python
   :start-at: import espdl

Button-Confirmed Single-Object Tracking
---------------------------------------

``espdl.NanoTrack`` uses three NanoTrack V2 INT8 models. Ledong Max has no SD card. For ``nanotrack_photos.py`` place the three models from ``models/nanotrack_v2/`` and two equally sized baseline JPEGs in ``/flash/``. Initialize on the center of the first photo and track in the second. P4 and S31 use P4 exports. S3 requires separate quantization and validation. The button example below targets P4 boards with an SD card.

``example/03-Machine-Learning/00-ESP-DL/nanotrack.py`` displays a centered 64x64 selection box. Place the target inside it and press BOOT (GPIO35 on ESP32-P4X-EYE and P4 Function EV Board) to start tracking; press again to return to selection. Missed matches keep the original template and continue local searching. The camera image is displayed at native size, center-cropped on smaller LCDs. Change ``BUTTON_PIN`` and ``BOX_SIZE`` for other hardware or target sizes. Inference precedes drawing so overlays do not enter model inputs.

The example uses a configurable ``MATCH_THRESHOLD = 0.95``. The displayed ``match`` value is a model score, not a target-identity probability.

.. literalinclude:: ../../../example/03-Machine-Learning/00-ESP-DL/nanotrack.py
   :language: python
   :start-at: from machine import Pin

``init(image, roi)`` caches target features, then frees the template model. Search and head models remain loaded; selecting a new target reloads the template model temporarily. Use unannotated RGB565 or grayscale images of the same dimensions throughout a track. The returned tuple is ``(x, y, w, h, score)``; below-threshold results return ``None`` without updating the previous search state. Scores do not guarantee target visibility. This is local single-object tracking without automatic global reacquisition or training of network weights.

Raw Output Tensors
------------------

.. code-block:: python

   import sensor, espdl

   model = espdl.Model("/sdcard/custom.espdl", mean=(0, 0, 0), std=(255, 255, 255), letterbox=True)
   try:
       print("inputs:", model.inputs())
       print("outputs:", model.outputs())
       img = sensor.snapshot()
       outputs = model.predict(img)
       for name, tensor in outputs.items():
           _, shape, dtype, exponent, raw = tensor
           print(name, shape, dtype, exponent, len(raw))
   finally:
       model.deinit()

Use :py:class:`Model` when the built-in task wrappers do not match a model's output layout. ESP-DL still performs image preprocessing and inference; ``predict()`` returns the raw output tensors so Python code can run the model-specific decode. ``inputs()`` and ``outputs()`` return ``TensorInfo`` tuples ``(name, shape, dtype, exponent)``. ``predict()`` returns ``RawTensor`` tuples ``(name, shape, dtype, exponent, bytes)`` keyed by output tensor name. Decode the raw bytes according to ``dtype``, apply the ESP-DL power-of-two ``exponent`` scale, and run logic such as sigmoid, box decode, NMS, softmax, or top-k selection. When ``letterbox=True``, remove the model-input padding before mapping coordinates back to the source image.

Object Detection
----------------

.. code-block:: python

   import sensor, espdl

   det = espdl.ESPDet("/sdcard/espdet_pico_224_224_face.espdl", score=0.5, nms=0.7)
   try:
       img = sensor.snapshot()
       for x, y, w, h, score, category in det.detect(img):
           img.draw_rectangle(x, y, w, h, color=(255, 0, 0), thickness=2)
           img.draw_string(x, max(0, y - 12), "%.2f:%d" % (score, category))
   finally:
       det.deinit()

``score`` removes low-confidence candidates, while ``nms`` controls suppression of overlapping boxes. Detection coordinates are mapped back to the input image and can be used directly for drawing. Load a model once and reuse it across frames; ``deinit()`` releases model weights and intermediate buffers.

On threaded builds, ``ESPDet.detect()`` releases the MicroPython interpreter lock during model execution so another thread can refresh the preview. Give the detector a separate image buffer to avoid overwriting its input. Calling ``detect()``, ``set_thresholds()`` or ``deinit()`` on the same detector during model execution raises ``OSError(EBUSY)``. Wait for the worker to finish before releasing the model.

PicoDet
-------

PicoDet is the detector family used by the bundled pedestrian model. Its anchor-point output tensors are decoded by ESP-DL's Pico postprocessor; this output layout is distinct from ESPDet and YOLO11.

PedestrianDetect
----------------

:py:class:`PedestrianDetect` is the Python API for the bundled 224x224 PicoDet pedestrian model. It uses the model's preprocessing defaults and returns the standard detection tuples:

.. code-block:: python

   det = espdl.PedestrianDetect(
       "/sdcard/pedestrian_detect/pedestrian_detect_pico.espdl",
       score=0.7,
       nms=0.5,
   )

Image Classification
--------------------

.. code-block:: python

   import espdl, image

   img = image.Image("/sdcard/cat.jpg").to_rgb565(copy=True)
   classifier = espdl.ImageNetCls(
       "/sdcard/imagenet_cls_mobilenetv2_s8_v1.espdl",
       topk=5,
       score=0.0,
   )
   try:
       for label, score in classifier.classify(img):
           print(label, "%.4f" % score)
   finally:
       classifier.deinit()

Classification returns up to ``topk`` ``(label, score)`` pairs ordered by the model output. Convert file images to RGB565 when necessary so the input format is accepted by the wrapper.

Pose Estimation
---------------

.. code-block:: python

   pose = espdl.YOLO11nPose("/sdcard/espdet_yolo11n_pose_160_160_coco.espdl", score=0.35, topk=5)
   try:
       img = sensor.snapshot()
       for x, y, w, h, score, category, keypoints in pose.detect(img):
           img.draw_rectangle(x, y, w, h, color=(255, 0, 0))
           for px, py in keypoints:
               if px > 0 and py > 0:
                   img.draw_circle(px, py, 2, color=(0, 255, 0), fill=True)
   finally:
       pose.deinit()

Each pose result contains 17 COCO keypoints. A missing or low-confidence point is returned as ``(0, 0)`` and should be skipped before drawing or computing joint geometry.

Adjust Thresholds at Runtime
----------------------------

.. code-block:: python

   det.set_thresholds(score=0.65, nms=0.6)

Thresholds can be changed without reloading the model, which is useful when adapting an application to lighting, distance, or scene-density changes.

Result tuples
-------------

- TensorInfo: ``(name, shape, dtype, exponent)``
- RawTensor: ``(name, shape, dtype, exponent, bytes)``
- Detection: ``(x, y, w, h, score, category)``
- Pose: ``(x, y, w, h, score, category, keypoints)`` with 17 COCO keypoints
- Classification: ``(label, score)``
- Tracking: ``(x, y, w, h, score)`` or ``None`` below the match threshold

.. seealso::

   :doc:`../concepts/ai-inference` describes the ESP-DL inference pipeline, the ``.espdl`` format, quantization, and pre-/post-processing. To deploy a new model, see :doc:`../how-to/add-model`.

   Runnable examples: ``example/03-Machine-Learning/00-ESP-DL`` (pedestrian detection, ESP-DL raw output decoding, ESPDet, YOLO11, pose, ImageNet classification, BOOT-confirmed NanoTrack tracking).

.. include:: _generated/espdl.rst
