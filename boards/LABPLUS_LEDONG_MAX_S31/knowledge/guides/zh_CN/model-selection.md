# 机器学习入门：从一张照片和一个数字学会推理

给开发板一张照片，怎么让它找到手掌？如果改成输入一个数字，它又能预测什么？这两个实验都不需要摄像头。先学会让模型算一次，再把它放进循环里。

## 1. 推理是怎么回事

人可以用许多标过手掌位置的照片训练模型。训练结束后，模型把学到的规律保存在文件里。开发板加载这个文件，接收一张新照片，算出手掌可能出现的位置。这个计算过程叫推理。

同一张照片可以问两个不同的问题。“有没有人？”需要分类模型，它给出各类别的分数。“人在哪里？”需要检测模型，它还会给出位置框。只有类别分数时，程序无法据此把人框出来。

本板有两套运行模型的工具。ESP-DL 使用 `.espdl` 文件，提供了多种现成的图像处理接口。TFLite Micro 使用 `.tflite` 文件，通过一套通用接口接收和返回数字。已有模型时按文件格式选，准备从零开始时按想得到的结果选。

## 2. 一段推理程序怎么写

- 开始时加载一次模型。文件放在板上，程序里的路径要与实际位置一致。
- 准备输入。照片可能要缩放，数字可能要换算成指定的数据类型。
- 调用模型。把输入交给它，得到位置、分数或预测值。
- 解释结果。用坐标画框，或把数字换算成能读懂的值。
- 结束时释放模型。把 `deinit()` 放进 `finally`，即使处理中途报错也能释放内存。

做实时识别时，把“准备输入 → 调用模型 → 解释结果”放进循环。加载和释放留在循环外。下面先各做一次，便于检查每一步。

## 3. ESP-DL：在照片里找到手掌

### 模型与示例

点击模型名查看文件，点击示例查看代码。先看一行就够了，第一次可以从本节的手掌实验开始。

| 想做什么 | 模型或下载说明 | 实现示例 |
| --- | --- | --- |
| 人脸检测 | [ESPDet Pico Face](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/models/espdet/pico/face/espdet_pico_224_224_face.espdl) | [人脸画框](example:espdet_face) |
| 人脸身份识别 | [MSR](https://github.com/espressif/esp-dl/blob/6d3c4da1087d35916858dd0f9b3e9d6a85186e11/models/human_face_detect/models/p4/human_face_detect_msr_s8_v1.espdl) + [MNP](https://github.com/espressif/esp-dl/blob/6d3c4da1087d35916858dd0f9b3e9d6a85186e11/models/human_face_detect/models/p4/human_face_detect_mnp_s8_v1.espdl) + [MFN](https://github.com/espressif/esp-dl/blob/6d3c4da1087d35916858dd0f9b3e9d6a85186e11/models/human_face_recognition/models/p4/human_face_feat_mfn_s8_v1.espdl) | [照片登记与比对](example:face_identity) · [摄像头与屏幕](example:face_identity_lcd) |
| 手掌检测 | [ESPDet Pico Hand](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/models/espdet/pico/hand/espdet_pico_224_224_hand.espdl) | 本节照片实验 |
| 猫 | [ESPDet Pico Cat](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/models/espdet/pico/cat/espdet_pico_224_224_cat.espdl) | [照片 · cat](example:pico_photo) |
| 狗 | [ESPDet Pico Dog](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/models/espdet/pico/dog/espdet_pico_224_224_dog.espdl) | [照片 · dog](example:pico_photo) |
| 区分猫和狗 | [ESPDet Pico Cat Dog](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/models/espdet/pico/cat_dog/espdet_pico_224_224_cat_dog.espdl) | [照片 · cat_dog](example:pico_photo) |
| 安全帽 | [ESPDet Pico Hardhat](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/models/espdet/pico/hardhat/espdet_pico_320_320_hardhat.espdl) | [照片 · hardhat](example:pico_photo) |
| 行人位置 | [PicoDet](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/models/pedestrian_detect/pedestrian_detect_pico.espdl) | [行人画框](example:pedestrian) |
| 通用物体检测 | [YOLO11n COCO](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/models/espdet/yolo11n/espdet_yolo11n_160_160_coco.espdl) | [屏幕画框](example:yolo_lcd) |
| 人体 17 个关键点 | [YOLO11n Pose](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/models/espdet/yolo11n-pose/espdet_yolo11n_pose_160_160_coco.espdl) | [人体姿态](example:pose) |
| 单件物品分类 | [MobileNetV2](https://github.com/espressif/esp-dl/blob/master/models/imagenet_cls/README.md) | [物品名称](example:single_object) |
| 单目标跟踪 | [NanoTrack V2](https://github.com/espressif/esp-vision/tree/c3c00044786555017b0c0d57af4e90ddc0912b16/models/nanotrack_v2) | [双图跟踪](example:track_photos) |

照片示例里把 TASK 改成对应名称，只需上传选中的模型和 photo.jpg。比如找猫和狗，使用 `espdet_pico_224_224_cat_dog.espdl`，类别 0 是猫，1 是狗。要学习模型如何输出坐标，可看 [用 Python 解码检测结果](example:espdl_raw)。

MobileNetV2 分类权重需另行下载。双图跟踪要准备三个模型。仅在其他芯片上验证的模型见官方模型索引。

### 人脸检测和人脸识别有什么区别

人脸检测回答“脸在哪里”。本板的 `espdl.ESPDet` 加载 Face 模型后，返回的是框、分数和类别。两个人都属于“脸”这一类，类别编号不能当作人员编号。

人脸识别回答“这是登记过的哪一位”。先运行[照片示例](example:face_identity)。如果 `hasattr(espdl, "FaceRecognizer")` 为假，需要更新固件。只支持检测的固件仍可运行人脸画框示例。

- 下载表中 MSR、MNP、MFN 三个链接里的原始文件，保留文件名，放到 `/flash/`，共 1,486,416 字节。S31 使用 `p4` 目录的 S8 v1 权重。本板优先用 MFN。官方还提供 [MBF](https://github.com/espressif/esp-dl/blob/6d3c4da1087d35916858dd0f9b3e9d6a85186e11/models/human_face_recognition/models/p4/human_face_feat_mbf_s8_v1.espdl)，它单个文件就需要 3,522,832 字节的连续内存，本板尚未验证。
- 经本人同意，把两人的单人正脸照保存为 `alice.jpg` 和 `bob.jpg`，再准备一张不同的 `query.jpg`。建议使用 320×240 的基线 JPEG，三张都放在 `/flash/`。`image.load()` 把照片解码成 RGB565。
- `faces.enroll(img, 1)` 给第一人登记编号 1，第二人用 2。每张登记照片必须恰好检测到一张脸。MSR 找候选框，MNP 标出五个关键点，固件把脸对齐后用 MFN 提取特征。登记保存的是一组数字，无需重新训练模型。
- `faces.recognize(img)` 把新脸和已登记的特征做余弦比对。`[]` 表示没有检测到脸；有脸时逐项读取 `(x, y, w, h, person_id, similarity)`。低于默认阈值 0.5 或登记库为空时编号为 `None`。试着把查询照片换成未登记的第三人，检查是否显示 Unknown。相似度不能当成身份概率。
- `faces.ids()` 查看编号，`faces.delete(2)` 删除第二人。编号范围 1 到 65535，最多 16 人，更新已有编号需先删除。`deinit()` 或重启后要重新登记。清空内存模板不会删除你上传的照片。

如果出现 `MemoryError`，先检查是哪个步骤失败。模型存储空间和运行内存要分开看。仅加载 MFN 权重就需要一块 1,295,200 字节的连续内存，另外还要给计算和图像留空间。优先在创建大图和显示缓冲前加载模型。重新加载前先 `faces.deinit()`，释放不再使用的图像引用（例如 `del img`），调用 `gc.collect()`。不要在每帧重建识别器。

接好摄像头后运行[实时示例](example:face_identity_lcd)。模型加载、登记都在循环外。循环里先取一帧，调用一次 `recognize`，最后画框、写屏。检测、对齐、特征提取和比对都由 C++ 完成。此示例没有活体检测，照片也可能匹配，不宜单独用于门禁。

想了解底层流程可读[乐鑫 C++ 示例](https://github.com/espressif/esp-dl/blob/6d3c4da1087d35916858dd0f9b3e9d6a85186e11/examples/human_face_recognition/main/app_main.cpp)。

### 准备一张照片

打开 [手掌模型文件页](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/models/espdet/pico/hand/espdet_pico_224_224_hand.espdl)，下载原始文件，保留文件名。准备一张手掌完整、光线充足的普通 JPEG 照片，建议 320×240 像素，保存为基线格式，命名为 `hand.jpg`。把两个文件都复制到板上的 `/flash/` 目录。

### 运行并读懂程序

```example
hand_photo
```

- `ESPDet(...)` 选好检测器。`score=0.5` 用来过滤低分结果，`nms=0.7` 用来去掉同一目标上多余的重叠框。第一次先用示例中的数值。
- `image.load()` 读取照片。`det.detect(img)` 会按模型要求处理图像，再返回检测结果。每个目标对应一组数据。
- `draw_rectangle()` 用前四个数画框。`img.flush()` 把画好框的图片提供给电脑预览。没有打开预览时也可以看串口输出。

### 怎样知道结果对不对

假设打印出 `[(40, 25, 90, 110, 0.92, 0)]`，表示找到一个候选目标。框的左上角在第 40 列、第 25 行，宽 90 像素，高 110 像素。最后两个数是分数和类别编号。这里的数值仅用于说明格式。

试着换一张没有手的照片再运行。如果输出 `[]`，说明没有目标通过筛选。要改成实时识别，先确认相机能正常取图，再把读照片换成 `sensor.snapshot()`，每次取一帧、检测一次、画一次框。

## 4. TFLite：用一个数字预测另一个数字

### 能用它做什么

本项目提供两个入门模型。`sine.tflite` 输入一个数，预测一个连续的数，这类任务叫回归。`person_detect.tflite` 输入一张 96×96 的灰度图，给出“无人”和“有人”两个分数，这类任务叫分类。想画出行人的位置，可选上一节的行人检测器（`espdl.PedestrianDetect`）。

还可以使用自己训练的传感器或声音分类模型。需要先确认固件支持模型用到的运算，并按训练时的方法整理输入数据。

### 模型与示例

| 想做什么 | 模型或下载说明 | 实现示例 |
| --- | --- | --- |
| 预测一个数 | [Sine MLP](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/models/tflite/sine/sine.tflite) | 本节实验和 [曲线对照](example:tf_curve) |
| 判断有没有人 | [MobileNet](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/models/tflite/person_detect/person_detect.tflite) | [有人或无人](example:tf_person) |

两个模型都调用 `tflite.Model.predict()`。正弦模型只需要一个数，人员分类需要把整张灰度图的像素按顺序填进去。换模型时要一起检查输入怎么准备、输出怎么解释。

### 先理解数字怎样进出模型

打开 [正弦模型文件页](https://github.com/espressif/esp-vision/blob/c3c00044786555017b0c0d57af4e90ddc0912b16/models/tflite/sine/sine.tflite)，下载原始文件并复制到 `/flash/sine.tflite`。这个模型学过正弦曲线。输入 1.57 时，理想结果接近 1。

模型用小整数保存数字。把 1.57 按模型给出的比例和零点转换成整数，叫量化。预测后再把整数换回小数，叫反量化。比例和零点从模型里读，换一个模型就可能不同。

### 运行并读懂程序

```example
tf_sine
```

- `input_shape` 表示模型需要多少个数、怎样排列。这里的 `(1, 1)` 表示每次只输入一个数。类型代码 `"b"` 表示使用有符号的 8 位整数，范围是 −128 到 127。
- `fill` 负责把输入换算成整数并写进缓冲区。`predict([fill])` 会调用它填入数据，再运行模型。
- `raw` 是模型返回的原始整数。最后一行计算用输出的零点和比例把它还原成小数。

### 换三个数字试试

把输入 `x` 依次改成 1.57、3.14 和 4.71，分别运行一次。预期结果依次接近 1、0 和 −1。预测会有误差，先看变化趋势是否一致。换成图像模型时，输入就变成许多按顺序排列的像素，不能继续使用这个只写一个数的 `fill` 函数。

## 5. 下一步做什么

如果你有摄像头，可以用同一个场景做两次实验。先用 TFLite 判断画面中有没有人，再用 ESP-DL 找出行人的位置。比较两次打印的结果，就能看出为什么第一段程序给分数，第二段还能画框。

遇到 `ENOENT`，先核对板上文件名和路径。遇到内存不足，先关闭之前的模型和显示界面，单独跑一次推理。确认结果正确后，再加入实时画面。
