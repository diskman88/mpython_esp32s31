# 乐鑫官方模型和示例对照表

左列打开乐鑫的原生示例或组件说明。右列打开本固件能完成同类任务的 MicroPython 示例。两边可能使用不同版本的模型。标为“仅原生参考”的项目需要 ESP-IDF 和 C++，不能把代码复制到板上当 Python 运行。

## ESP-DL

根据 [ESP-DL 模型库](https://github.com/espressif/esp-dl/blob/master/models/README.md) 的 ESP32-S31 和全系列条目整理。芯片支持不代表板上已接入相应外设。首次运行请按右列示例指定的文件准备模型。

| 官方项目 | 解决的问题 | 本板 Python 示例 |
| --- | --- | --- |
| [人脸检测](https://github.com/espressif/esp-dl/tree/master/examples/human_face_detect) | 画人脸框，不能确定身份 | [espdet_face](example:espdet_face) |
| [人脸识别](https://github.com/espressif/esp-dl/tree/master/examples/human_face_recognition) | 登记人脸，查询身份与相似度 | [照片登记与比对](example:face_identity) · [摄像头与屏幕](example:face_identity_lcd) |
| [手掌检测](https://github.com/espressif/esp-dl/tree/master/examples/hand_detect) | 手掌位置 | [pico_photo](example:pico_photo) |
| [手势分类](https://github.com/espressif/esp-dl/tree/master/examples/hand_gesture_recognition) | 从手部图像判断手势 | 仅原生参考 |
| [猫检测](https://github.com/espressif/esp-dl/tree/master/examples/cat_detect) | TASK 设为 cat | [pico_photo](example:pico_photo) |
| [狗检测](https://github.com/espressif/esp-dl/tree/master/examples/dog_detect) | TASK 设为 dog | [pico_photo](example:pico_photo) |
| [行人检测](https://github.com/espressif/esp-dl/tree/master/examples/pedestrian_detect) | 行人位置 | [pedestrian](example:pedestrian) |
| [行人重识别](https://github.com/espressif/esp-dl/tree/master/examples/person_reid) | 比较不同画面里的行人外观 | 仅原生参考 |
| [ImageNet 分类](https://github.com/espressif/esp-dl/tree/master/examples/mobilenetv2_cls) | 单件物品的类别和分数 | [single_object](example:single_object) |
| [YOLO11n 检测](https://github.com/espressif/esp-dl/tree/master/examples/yolo11_detect) | COCO 多目标框 | [yolo_lcd](example:yolo_lcd) |
| [YOLO11n 姿态](https://github.com/espressif/esp-dl/tree/master/examples/yolo11_pose) | 人体关键点 | [pose](example:pose) |
| [YOLO11n 实例分割](https://github.com/espressif/esp-dl/tree/master/examples/yolo11_seg) | 逐个物体给出像素掩码 | 仅原生参考 |
| [YOLO26 检测](https://github.com/espressif/esp-dl/tree/master/examples/yolo26_detect) | 另一种目标检测，解码方式不同 | 仅原生参考 |
| [声纹验证](https://github.com/espressif/esp-dl/tree/master/examples/speaker_verification) | 判断两段语音是否来自同一人 | 仅原生参考 |
| [DOAnet 声源方向](https://components.espressif.com/components/espressif/doanet) | 四麦克风阵列估计声音方向 | 仅原生参考 |
| [运动检测](https://github.com/espressif/esp-dl/tree/master/examples/motion_detect) | 比较连续画面，不需神经网络 | 可用 image 实现 |
| [颜色检测](https://github.com/espressif/esp-dl/tree/master/examples/color_detect) | 跟踪颜色区域，不需神经网络 | 可用 image 实现 |

运动和颜色检测属于传统图像处理。可分别参考 [帧差](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/example/02-Image-Processing/01-Image-Filters/difference.py) 与 [颜色区域](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/example/02-Image-Processing/02-Color-Tracking/find_blobs.py) 示例。

LTDETRv2 和 [PP-OCRv6](https://github.com/espressif/esp-dl/tree/master/examples/pp_ocr_v6) 的官方原生组件在上述清单中列为 ESP32-P4。ESP-VISION 另有 OCR 脚本，不能据此认定 S31 上已验证。NanoTrack V2 属于 ESP-VISION 的另一条现成路径，可用 [两张照片跟踪目标](example:track_photos) 体验。

## 人脸识别的原生示例怎么读

对照[乐鑫 C++ 示例](https://github.com/espressif/esp-dl/blob/6d3c4da1087d35916858dd0f9b3e9d6a85186e11/examples/human_face_recognition/main/app_main.cpp)和[板上 Python 示例](example:face_identity)。本板 `espdl.FaceRecognizer` 在 C++ 中使用 ESP-DL 的检测、对齐和特征处理器，并将模板保存在识别器内存中。官方示例使用文件数据库。

- 准备两张同一人的不同照片，一张登记，一张测试。另用未登记人员的照片检查误认。使用获得本人同意的照片。
- 检测。`HumanFaceDetect` 定位人脸，识别组件根据检测信息提取面部特征。
- 登记。`HumanFaceRecognizer` 使用 `enroll()` 把特征存入数据库。应用另外保存人员编号与显示名称的关系。
- 识别。用 `recognize()` 处理测试照片，读取匹配编号和相似度。无可靠匹配时显示未知，不能直接使用检测框的类别编号。
- 结束实验。官方示例清空的是演示数据库。自己的项目应单独管理测试数据，保留正式登记记录。

[识别组件](https://components.espressif.com/components/espressif/human_face_recognition) 的特征模型有 MFN、MBF 两种。它们与 ESPDet Pico Face 分工不同，不能直接替换检测示例的模型文件。

## TensorFlow Lite Micro

[乐鑫的 TFLite Micro 项目](https://github.com/espressif/esp-tflite-micro) 提供以下三个示例。右列是本固件的对应实验。Micro Speech 需要音频采样和特征提取，使用 `tflite.Model` 时要单独实现这些步骤。

| 官方项目 | 解决的问题 | 本板 Python 示例 |
| --- | --- | --- |
| [Hello World](https://github.com/espressif/esp-tflite-micro/tree/master/examples/hello_world) | 正弦数值预测 | [tf_curve](example:tf_curve) |
| [Person Detection](https://github.com/espressif/esp-tflite-micro/tree/master/examples/person_detection) | 判断有没有人 | [tf_person](example:tf_person) |
| [Micro Speech](https://github.com/espressif/esp-tflite-micro/tree/master/examples/micro_speech) | 关键词分类，另需音频预处理 | 仅原生参考 |
