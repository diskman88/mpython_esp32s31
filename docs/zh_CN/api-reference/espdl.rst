espdl -- 模型推理
=================

:link_to_translation:`en:[English]`

``espdl`` 模块在采集到的图像上运行 ESP-DL 的 ``.espdl`` 模型，并提供常见任务封装：目标检测（:py:class:`PedestrianDetect`\ 、:py:class:`ESPDet`\ 、:py:class:`YOLO11`\ ）、姿态估计（:py:class:`YOLO11nPose`\ ）、图像分类（:py:class:`ImageNetCls`\ ）和单目标追踪（:py:class:`NanoTrack`\ ），同时可通过 :py:class:`Model` 将 ESP-DL 原始输出 tensor 暴露给 Python。

对于支持编译期算子裁剪的 ESP-DL 版本，固件保留完整算子集合，避免设备存储中加载的模型被内置组件请求的算子范围限制。模型格式、目标芯片兼容性、可用内存和应用分区大小仍然会影响模型运行。

人脸身份识别（乐动掌控Max）
----------------------------------

启用 ``ESP_VISION_ENABLE_FACE_RECOGNITION`` 的乐动掌控Max 固件提供 ``espdl.FaceRecognizer``。把 `MSR <https://github.com/espressif/esp-dl/blob/6d3c4da1087d35916858dd0f9b3e9d6a85186e11/models/human_face_detect/models/p4/human_face_detect_msr_s8_v1.espdl>`__、`MNP <https://github.com/espressif/esp-dl/blob/6d3c4da1087d35916858dd0f9b3e9d6a85186e11/models/human_face_detect/models/p4/human_face_detect_mnp_s8_v1.espdl>`__ 和 `MFN <https://github.com/espressif/esp-dl/blob/6d3c4da1087d35916858dd0f9b3e9d6a85186e11/models/human_face_recognition/models/p4/human_face_feat_mfn_s8_v1.espdl>`__ 的原始文件上传到 ``/flash/``。构造时按顺序校验 p4/S31 S8 v1 文件内容。第三个也支持 `MBF <https://github.com/espressif/esp-dl/blob/6d3c4da1087d35916858dd0f9b3e9d6a85186e11/models/human_face_recognition/models/p4/human_face_feat_mbf_s8_v1.espdl>`__。本板推荐 MFN。加载 MFN 或 MBF 权重分别需要连续的 1,295,200 或 3,522,832 字节，推理还要额外内存。应先加载模型，再创建大图和显示缓冲。只画框可使用 ``ESPDet``。

征得同意后准备两个单人正脸的基线 JPEG 和另一张查询照片。只在循环外加载模型并登记。每帧调用一次 ``recognize``，原生代码负责两级检测、五点对齐、特征提取和余弦比对。无脸返回空列表；有脸但未匹配时编号为 ``None``，空库的相似度为 0。默认阈值为 0.5，分数不是概率。没有活体检测。登记编号为 1 至 65535，最多 16 人。重复编号或登记照片人脸数不等于一时抛出 ``ValueError``。删除后可再次登记。释放对象或重启会清空内存模板，照片仍在文件系统中。

.. literalinclude:: ../../../example/03-Machine-Learning/00-ESP-DL/face_identity.py
   :language: python
   :start-at: import espdl

按键确认单目标追踪
------------------

``espdl.NanoTrack`` 使用 NanoTrack V2 的三个 INT8 模型。乐动掌控Max 没有 SD 卡，请按 ``nanotrack_photos.py`` 把 ``models/nanotrack_v2/`` 中的三个模型和两张相同尺寸的基线 JPEG 放到 ``/flash/`` 根目录。用第一张照片的中心区域初始化，在第二张照片中追踪。P4 和 S31 使用 P4 导出物。S3 需要单独量化和验证。下面的按键示例面向带 SD 卡的 P4 开发板。

``example/03-Machine-Learning/00-ESP-DL/nanotrack.py`` 默认显示中心 64x64 选框。将目标放入框内，按 BOOT 键（ESP32-P4X-EYE 和 P4 Function EV Board 均为 GPIO35）开始追踪；再次按键返回选框状态。丢失目标后保留原模板并继续局部搜索。相机图像按原尺寸显示，小屏幕只裁切中心区域，不缩放。可通过 ``BUTTON_PIN`` 和 ``BOX_SIZE`` 适配其他硬件或目标尺寸。推理在绘制标注前完成，避免图形进入模型输入。

示例使用可配置的 ``MATCH_THRESHOLD = 0.95``，画面上的 ``match`` 是模型匹配分数，不是目标身份正确的概率。

.. literalinclude:: ../../../example/03-Machine-Learning/00-ESP-DL/nanotrack.py
   :language: python
   :start-at: from machine import Pin

``init(image, roi)`` 缓存目标特征，然后释放模板模型；搜索模型和 head 常驻，重新框选时临时重载模板模型。同一次追踪使用尺寸不变、未绘制标注的 RGB565 或灰度图像。结果为 ``(x, y, w, h, score)``；低于阈值时返回 ``None``，不更新上一搜索状态。分数不能保证目标仍然可见。这是局部单目标追踪，不包含全局自动找回或网络权重训练。

原始输出 tensor
---------------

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

当内置任务封装不匹配模型输出布局时，可使用 :py:class:`Model`\ 。ESP-DL 仍负责图像预处理和推理；``predict()`` 返回原始输出 tensor，Python 代码再执行模型相关解码。``inputs()`` 和 ``outputs()`` 返回 ``TensorInfo`` 元组 ``(name, shape, dtype, exponent)``。``predict()`` 返回按输出 tensor 名称索引的 ``RawTensor`` 元组 ``(name, shape, dtype, exponent, bytes)``。应根据 ``dtype`` 解包原始字节，应用 ESP-DL 的二次幂 ``exponent`` 量化比例，再执行 sigmoid、框解码、NMS、softmax 或 top-k 选择等逻辑。若启用 ``letterbox=True``，将坐标映射回源图像前需要先去除模型输入中的 padding。

目标检测
--------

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

``score`` 用于过滤低置信度候选框，``nms`` 用于控制重叠检测框的抑制。检测坐标会映射回输入图像，可直接用于绘图。模型应加载一次并在多帧之间复用；``deinit()`` 会释放模型权重和中间缓冲区。

在启用线程的固件中，``ESPDet.detect()`` 在模型计算阶段释放 MicroPython 解释器锁，其他线程可以刷新预览。请给检测线程独立的图像缓冲区，避免相机覆盖输入。同一检测器计算期间再次调用 ``detect()``、``set_thresholds()`` 或 ``deinit()`` 会触发 ``OSError(EBUSY)``。退出时先等待检测线程结束，再释放模型。

PicoDet
-------

PicoDet 是仓库自带行人模型采用的检测器家族。它的 anchor-point 输出 tensor 由 ESP-DL 的 Pico 后处理器解码，输出布局与 ESPDet、YOLO11 不同。

PedestrianDetect
----------------

:py:class:`PedestrianDetect` 是仓库自带 224x224 PicoDet 行人模型的 Python API。它使用该模型的预处理默认值，并返回标准检测元组：

.. code-block:: python

   det = espdl.PedestrianDetect(
       "/sdcard/pedestrian_detect/pedestrian_detect_pico.espdl",
       score=0.7,
       nms=0.5,
   )

图像分类
--------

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

分类结果按照模型输出顺序返回最多 ``topk`` 个 ``(label, score)`` 元组。必要时应将文件图像转换为 RGB565，确保输入格式可被封装层接受。

姿态估计
--------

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

每个姿态结果包含 17 个 COCO 关键点。缺失或低置信度关键点会返回为 ``(0, 0)``，绘图或计算关节几何关系前应将其跳过。

运行时调整阈值
--------------

.. code-block:: python

   det.set_thresholds(score=0.65, nms=0.6)

无需重新加载模型即可修改阈值，适合应用根据光照、距离或场景目标密度的变化进行动态调整。

结果元组
--------

- TensorInfo：``(name, shape, dtype, exponent)``
- RawTensor：``(name, shape, dtype, exponent, bytes)``
- 检测：``(x, y, w, h, score, category)``
- 姿态：``(x, y, w, h, score, category, keypoints)``\ ，含 17 个 COCO 关键点
- 分类：``(label, score)``
- 追踪：``(x, y, w, h, score)``，低于匹配阈值时为 ``None``

.. seealso::

   :doc:`../concepts/ai-inference` 介绍 ESP-DL 推理流程、``.espdl`` 格式、量化以及 前后处理。部署新模型请参见 :doc:`../how-to/add-model`\ 。

   可运行示例：``example/03-Machine-Learning/00-ESP-DL``\ （行人检测、ESP-DL 原始输出解码、ESPDet、YOLO11、姿态、ImageNet 分类、BOOT 按键确认的 NanoTrack 追踪）。

.. include:: _generated/espdl.rst
