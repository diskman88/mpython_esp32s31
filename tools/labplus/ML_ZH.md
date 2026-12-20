# 乐动掌控Max 上的模型选择与推理

[English](ML.md) · [固件开发指南](README_ZH.md) · [espdl 接口](../../docs/zh_CN/api-reference/espdl.rst) · [tflite 接口](../../docs/zh_CN/api-reference/tflite.rst)

两条路径均在板端离线推理。PC 负责训练、转换和量化。先看任务需要的输出，再看现有权重的格式。两套运行时可编入同一固件，应用按需加载其中的模型。扩展名不能互换。MobileNet、YOLO 是网络家族名，同一家族的不同导出文件可能需要不同的运行时和解码器。

## 能直接选什么

以下路径相对 [models/](../../models)。示例相对 [00-ESP-DL](../../example/03-Machine-Learning/00-ESP-DL) 或 [01-TFLite](../../example/03-Machine-Learning/01-TFLite)。表中列出仓库资产与绑定的对应关系，未逐个在 S31 上验证速度、内存和精度。

| 任务和结果 | 模型文件或目录 | Python 入口 | 示例与限制 |
| --- | --- | --- | --- |
| 手、脸、猫、狗、猫狗、安全帽的位置框 | `espdet/pico/{hand,face,cat,dog,cat_dog,hardhat}/` | `espdl.ESPDet(path).detect(img)` | `espdet_pico.py` 默认人脸，换成匹配的权重。前五种输入 224×224，安全帽 320×320。人脸框不提供身份，手框不提供手势或手指关键点。 |
| 人脸登记与身份比对 | [MSR](https://github.com/espressif/esp-dl/blob/6d3c4da1087d35916858dd0f9b3e9d6a85186e11/models/human_face_detect/models/p4/human_face_detect_msr_s8_v1.espdl) + [MNP](https://github.com/espressif/esp-dl/blob/6d3c4da1087d35916858dd0f9b3e9d6a85186e11/models/human_face_detect/models/p4/human_face_detect_mnp_s8_v1.espdl) + [MFN](https://github.com/espressif/esp-dl/blob/6d3c4da1087d35916858dd0f9b3e9d6a85186e11/models/human_face_recognition/models/p4/human_face_feat_mfn_s8_v1.espdl) | `espdl.FaceRecognizer(msr, mnp, feature)` | [face_identity.py](../../example/03-Machine-Learning/00-ESP-DL/face_identity.py) · [face_identity_lcd.py](../../example/03-Machine-Learning/00-ESP-DL/face_identity_lcd.py) |
| 行人位置框 | `pedestrian_detect/pedestrian_detect_pico.espdl` | `espdl.PedestrianDetect(path).detect(img)` | `pedestrian_detect.py` 使用 PicoDet 专用解码。 |
| 常见物品和人，多个框与类别 | `espdet/yolo11n/espdet_yolo11n_160_160_coco.espdl` | `espdl.YOLO11(path).detect(img)` | `yolo11.py`、`yolo11_lcd.py`。COCO 80 类，类别编号按标签表解释。 |
| 人体姿态 | `espdet/yolo11n-pose/espdet_yolo11n_pose_160_160_coco.espdl` | `espdl.YOLO11nPose(path).detect(img)` | `yolo11n_pose.py` 返回框和 17 个人体关键点。 |
| 框选后持续跟踪一个目标 | `nanotrack_v2/` 的 template、search、head 三个模型 | `espdl.NanoTrack(template, search, head)` | 乐动掌控Max 运行 `nanotrack_photos.py`，带按键和 SD 卡的 P4 示例为 `nanotrack.py`。先 `init(img, roi)`，再 `track(img)`。跟踪不提供类别。 |
| 文字区域与内容 | `pp_ocr_v6/` 下 det、rec 和字符表 `pp_ocr_v6_charset.dat` | 两个 `espdl.Model` 加 Python 解码 | `pp_ocr_v6.py`。检测输入 736×736，先核对内存和按钮接线。 |
| 单个居中物体是什么 | 另取兼容的 `imagenet_cls_mobilenetv2_s8_v1.espdl`，仓库未附此权重 | `espdl.ImageNetCls(path, topk=1, score=0.0).classify(img)` | `imagenet_cls.py`、`imagenet_cls_lcd.py`。返回标签和分数，没有位置框。 |
| 画面里有没有人 | `tflite/person_detect/person_detect.tflite` | `tflite.Model(path).predict([fill])` | `person_detection.py`。MobileNet，96×96 灰度输入，输出无人、有人两个分数，没有框和人数。 |
| 单变量数值回归 | `tflite/sine/sine.tflite` | `tflite.Model(path).predict([fill])` | `sine.py`。单个 INT8 输入和输出，近似正弦，免摄像头。 |

## 从文件到结果

1. 板上先 `import espdl, tflite`。乐动掌控Max 无 SD 卡，从本板示例包选程序，按依赖清单把文件复制到 `/flash` 对应路径。上游通用示例可能使用 `/sdcard`，须核对接线和路径。用 `os.stat(path)[6]` 对照电脑上的文件长度。更换同一接口兼容的权重通常无需重新烧录。JSON 供目录展示，OCR 字符表则需随模型上传。
2. 无摄像头时可先跑 [sine.tflite](../../models/tflite/sine/sine.tflite)，文件大小 2488 字节。示例中的写入函数仅适用于这份 INT8 标量模型。输入 1.57，反量化输出应接近 1。`ram` 是推理工作区大小，整机内存还包含模型数据、输入输出、图像等。

   [查看完整代码 · sine_once.py](../../example/03-Machine-Learning/01-TFLite/sine_once.py)

3. 用 [手掌模型](../../models/espdet/pico/hand/espdet_pico_224_224_hand.espdl) 和自己准备的基线 JPEG 做一次检测。框的格式为 `(x, y, w, h, score, category)`。`[]` 表示没有通过阈值的目标。`flush()` 提供上位机预览，独占实屏时用 `display.Display()` 的 `write(img)`，最后 `deinit()`。

   [查看完整代码 · hand_photo.py](../../example/03-Machine-Learning/00-ESP-DL/hand_photo.py)

4. 接入摄像头时，按 `espdet_pico.py` 在循环前调用 `sensor.reset()`、`sensor.set_pixformat(sensor.RGB565)`、`sensor.set_framesize(sensor.QVGA)`。每帧用 `sensor.snapshot()` 代替 `image.load()`。只初始化一次模型，退出用 `finally` 释放。要用 LVGL 时沿用画布路径，避免第二个屏幕所有者。用 `time.ticks_ms()` 与 `time.ticks_diff()` 分开测采集、推理和显示。推理同步阻塞 VM，可降低推理频率并在间隔内刷新画面，不能借此缩短单次推理。

## 自有模型与源码入口

| 位置 | ESP-DL | TensorFlow Lite Micro |
| --- | --- | --- |
| [IDF 6.1 依赖](../../overlay/component_yml/release6.1/idf_component.yml) | `espressif/esp-dl` 3.3.13 | `espressif/esp-tflite-micro` 1.3.7 |
| [编译入口](../../micropython.cmake) | [py_espdl.cpp](../../modules/py_espdl.cpp) 和 [nanotrack.cpp](../../platform/nanotrack.cpp) | [py_tflite.cpp](../../modules/py_tflite.cpp)，查 `MicroMutableOpResolver` 和 `Add...` 注册项 |
| 接口声明 | [espdl.pyi](../../stubs/espdl.pyi) | [tflite.pyi](../../stubs/tflite.pyi) |
| 通用入口 | `espdl.Model(path)` 接收图像，`inputs()`、`outputs()` 查元数据，`predict(img)` 返回按名字索引的原始张量。 | `tflite.Model(path)` 接收每个输入对应的 `ulab` 数组或填充函数，`predict([input])` 返回原始数组列表，可传回调。 |

- ESP-DL 自训图像模型可从 ONNX 经 ESP-PPQ 转换，选择目标 `esp32s31`，使用代表性样本校准。核对算子、输入颜色顺序、均值、标准差、缩放补边、输出布局及标签顺序。输出匹配现有任务类时优先复用，否则照 `espdet_pico_python.py` 做解码和坐标还原。`espdl.load_model(path, profile=True)` 检查加载后释放，不能代替持久实例。
- TFLite 可尝试自训手势时序、音频分类、传感器回归或自定义图像分类。需另外提供兼容模型并实现采样窗口、归一化或音频特征与标签解释。先查 `input_shape`、`input_dtype`、`input_scale`、`input_zero_point` 及对应输出属性。逐张量量化使用 `q = round(x / scale) + zero_point`，限制到目标类型范围；还原用 `(q - zero_point) * scale`。浮点张量直接读写。`"b"` 是 INT8，`"B"` 是 UINT8，`"f"` 是 float32。
- 对照相同固定样本的 PC 和板端输出。`ENOENT` 先核对路径；加载失败看格式、算子、版本和连续内存；结果异常再查预处理与输出解码。不要按模型文件大小估算峰值 RAM。二维码、条形码和颜色阈值使用 `image` 的对应方法即可。语音识别的 `audio` 和 ESP-SR 另有模型加载链路。

## 官方资料

- [ESP-VISION · AI 推理](https://docs.espressif.com/projects/esp-vision/zh_CN/latest/esp32s31/concepts/ai-inference.html) · [Adding a model](https://docs.espressif.com/projects/esp-vision/en/latest/esp32s31/how-to/add-model.html) · [espdl API](https://docs.espressif.com/projects/esp-vision/en/latest/esp32s31/api-reference/espdl.html)
- [ESP-DL](https://github.com/espressif/esp-dl) · [ESP-PPQ](https://docs.espressif.com/projects/esp-dl/en/latest/tutorials/how_to_quantize_model.html) · [ImageNet models](https://github.com/espressif/esp-dl/blob/master/models/imagenet_cls/README.md)
- [Espressif esp-tflite-micro](https://github.com/espressif/esp-tflite-micro) · [Google LiteRT for Microcontrollers](https://ai.google.dev/edge/litert/microcontrollers/overview)
