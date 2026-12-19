许可证
======

:link_to_translation:`en:[English]`

本章是 ESP-VISION 许可证相关说明的唯一参考。这里的内容用于帮助开发者理解代码来源，不构成法律意见；具体义务始终以对应版本的许可证原文和源文件头为准。

ESP-VISION 自有代码（``platform/``、大部分 ``modules/``、``boards/`` 以及构建文件）以 Apache License 2.0 发布，记录在仓库顶层的 ``LICENSE`` 中。引入的第三方代码保持其源文件、SPDX 标识或上游许可证声明的原始许可证；仓库顶层 ``LICENSE`` 不会覆盖或替换这些许可证。

许可证清单
----------

下表列出与分发最相关的直接依赖。它不是所有传递依赖的完整清单。

.. list-table::
   :header-rows: 1
   :widths: 22 26 32 20

   * - 项目或代码
     - 本地路径
     - 在 ESP-VISION 中的作用
     - 许可证
   * - Ledong mPython 内置图标
     - ``assets/ledong_icons.dat``、``assets/ledong_icons.LICENSE.txt``
     - 参考项目的原始 PNG 图标及图标编号
     - 著作权人授权 ESP-VISION 使用和分发；详见随附授权说明
   * - `思源黑体 <https://github.com/adobe-fonts/source-han-sans>`__
     - ``assets/heiti_20.c``、``assets/heiti_21.c``、``assets/heiti_22.c``、``assets/heiti_24.c``、``assets/OFL-Source-Han-Sans.txt``
     - 用户提供的 LVGL 位图字体，生成信息中的源文件名标明思源黑体 SC Medium
     - SIL Open Font License 1.1；版权声明和许可全文见附带文件
   * - `esptool-js 0.7.1 <https://github.com/espressif/esptool-js/tree/v0.7.1>`__
     - ``host/device-core/package.json`` 依赖，由 ``src/rom_loader.js`` 延迟加载
     - 浏览器 Web Serial 与 Node 共用的官方 ROM 后端；上游 ``src/targets/stub_flasher/README.md`` 标明 stub 来源为 esp-flasher-stub v1.2.2（set 2）
     - Apache-2.0（安装包 ``LICENSE``）；stub 二进制双许可 Apache-2.0/MIT。作为依赖安装，实例级适配不修改上游源文件。间接依赖 pako 保留其 MIT/Zlib 声明，atob-lite 保留 MIT。
   * - @serialport/bindings-cpp 13.0.0; Koffi 2.16.3
     - ``host/device-core/package.json`` optional dependencies; CLI/plugin native bundles
     - 原生串口与 Linux USJ 控制线；原版 npm 预编译二进制和加载器
     - MIT; original package licenses and Koffi Node API/cnoke notices retained in portable bundles
   * - Device Core 主机 SDK
     - ``host/device-core``
     - EV-MUX v4 主机通信、Python、资源文件、发现及图像接入
     - Apache-2.0（``host/device-core/LICENSE``）；历史 MIT 声明保留于 ``NOTICE``
   * - 设备端相机/LCD 测试片段
     - ``host/device-core/tests/fixtures/device-checks.py``
     - 从固件测试迁入的真机验收函数，不包含在 npm 包中
     - Apache-2.0，保留原版权声明
   * - `sync-pr-to-gitlab <https://github.com/espressif/sync-pr-to-gitlab>`__ (6ea5db6)
     - ``.github/actions/sync-pr-to-gitlab``
     - GitHub PR 到 GitLab MR 的同步，移除 Jira 专用元数据；保留上游 Python 版权和许可证声明
     - Apache-2.0
   * - `MicroPython <https://github.com/micropython/micropython>`__ v1.28.0
     - ``lib/micropython``
     - Python 运行时与 ESP32 port 基线
     - MIT
   * - `micropython-lib <https://github.com/micropython/micropython-lib>`__ ntptime
     - ``lib/micropython/lib/micropython-lib/micropython/net/ntptime``
     - 冻结进 Ledong Max S31 固件的 NTP 客户端
     - MIT；上游许可文本位于 ``lib/micropython/lib/micropython-lib/LICENSE``
   * - Labplus mPython 传感器兼容接口
     - ``boards/LABPLUS_LEDONG_MAX_S31/ledong_sensors.py``
     - 运动和磁力接口适配自参考项目的 mPython 板级模块；光照接口适配现有 ESP-VISION 驱动
     - MIT；源码中保留上游署名和许可声明
   * - Ledong Max S31 扩展接口
     - ``boards/LABPLUS_LEDONG_MAX_S31/{mpython,servo,hcsr04}.py``
     - 独立实现。接口参照 labplus-cn/labplus_mpython_esp32s3 的 a88e7ad0 版本，``port/boards/labplus_Ledong_v2/modules/{mpython,servo}.py`` 标注 MIT，``port/modules/hcsr04.py`` 标注 Apache-2.0。
     - 本仓库实现采用 Apache-2.0
   * - Ledong Max S31 教育扩展
     - ``boards/LABPLUS_LEDONG_MAX_S31/extensions/``
     - 教育接口、外设、串口、网络和图形。参考接口与声明见 :doc:`/target-support/labplus`。
     - 独立实现为 Apache-2.0。``adafruit_miniqr.py`` 改编自 Labplus a88e7ad0 的同名模块，保留 Kazuhiko Arase、Sam Curren 和 Adafruit 的署名及 MIT 许可。
   * - micropython-lib 扩展依赖
     - ``lib/micropython/lib/micropython-lib/``
     - dht、onewire、ds18x20、neopixel、umqtt.simple、umqtt.robust 及其依赖
     - MIT，保留上游许可和文件声明。
   * - MicroPython 执行与线程适配
     - ``overlay/micropython/shared/runtime/pyexec.c``、``overlay/micropython/ports/esp32/mpthreadport.c``
     - 基于固定上游文件捕获和继承会话来源，保留原版权和许可证头
     - MIT
   * - MicroPython 复合 USB 描述符适配
     - ``overlay/micropython/shared/tinyusb/mp_usbd_descriptor.c`` （v1.28.0 基线）
     - CDC/MSC/UVC 描述符及速率适配，保留上游许可证头
     - MIT
   * - OV2710 定时器生命周期适配
     - ``tools/prepare_ov2710.py``、``platform/ov2710_lifecycle.inc`` 与原样测试源 ``tools/tests/fixtures/ov2710/upstream.c``；esp_cam_sensor 2.4.0，提交 ``8fc931636ffa937c89cab53b53f4ce380190c1a4``
     - 构建时校验并复制 ``sensors/ov2710/ov2710.c``（SHA-256 ``4a9af395151527b156b1d685c39b298502490f33a8391a641a51ac72b3bc8876``）；确认回调停止后才释放 SCCB，保留原始文件头，不修改托管组件
     - Apache-2.0
   * - TinyUSB UVC 传输适配
     - ``overlay/micropython/shared/tinyusb/esp_vision_video_transfer.inc``、``tools/patches/tinyusb-uvc-lifetime.patch``；espressif/tinyusb 0.19.0~3，提交 ``ab4a1817907ed865b10a712b5e03e5e0a9902df5``
     - 构建时生成经检查的 ``src/class/video/video_device.c`` 副本；终止失败或短包 ISO 帧，单独报告失败完成，并保留原版权和许可证头
     - MIT
   * - `micropython-ulab <https://github.com/v923z/micropython-ulab>`__ 6.12
     - ``lib/ulab``
     - 数组与数值计算
     - MIT
   * - `LVGL <https://github.com/lvgl/lvgl>`__ 9.5.0 和 `LVGL MicroPython 绑定 <https://github.com/lvgl/lv_binding_micropython>`__
     - 组件仓库和 ``lib/lv_binding_micropython``
     - 图形库和 Python 绑定生成器
     - MIT；适用上游许可证声明
   * - `esp_lvgl_port <https://components.espressif.com/components/espressif/esp_lvgl_port/versions/2.9.2>`__ 2.9.2
     - 组件仓库；``tools/prepare_lvgl_port.py``、``tools/prepare_lvgl_display.py`` 与 ``tools/tests/fixtures/lvgl_port/`` 中的原样测试源
     - ESP-IDF 显示与输入集成；构建时生成经校验的副本，将 LVGL 工作投递到 VM
     - Apache-2.0；保留上游源码头
   * - `OpenMV v5.0.0 <https://github.com/openmv/openmv/tree/v5.0.0>`__ ``imlib`` 子集
     - ``components/imlib``
     - 图像处理与绘制算法
     - MIT，部分文件单独授权
   * - OpenMV Python 绑定代码
     - ``modules/py_image*``、``modules/py_helper*``
     - OpenMV 风格的 ``image`` API 绑定
     - MIT
   * - OpenMV 软件 JPEG 适配
     - ``components/imlib/upstream/jpege.c``
     - 将量化器缓存初值设为无效哨兵，确保首次以质量 100 编码也会初始化量化表；保留 OpenMV 原始 MIT 声明
     - MIT
   * - OpenMV AprilTag 实现
     - ``components/imlib/upstream/apriltag.c``
     - AprilTag 与矩形检测
     - BSD-2-Clause
   * - `ZXing-C++ <https://github.com/zxing-cpp/zxing-cpp>`__ v3.0.2
     - ``lib/zxing-cpp``
     - 一维条码识别后端
     - Apache-2.0
   * - `ESP-DL <https://github.com/espressif/esp-dl>`__
     - Component Registry
     - 模型推理运行时
     - MIT
   * - `TensorFlow Lite Micro / esp-tflite-micro <https://github.com/espressif/esp-tflite-micro>`__
     - Component Registry
     - TensorFlow Lite Micro 推理运行时
     - Apache-2.0
   * - `esp_new_jpeg <https://github.com/espressif/esp-adf-libs/tree/master/esp_new_jpeg>`__
     - Component Registry
     - 软件 JPEG 编解码
     - Espressif MIT（限乐鑫产品）
   * - `esp32-camera <https://github.com/espressif/esp32-camera>`__
     - Component Registry
     - 相机驱动
     - Apache-2.0
   * - `esp_lcd_st7102 <https://components.espressif.com/components/kevincoooool/esp_lcd_st7102/versions/1.0.4/readme>`__ v1.0.4
     - Component Registry
     - Ledong Max S31 的 ST7102 液晶面板驱动
     - 包元数据和 LICENSE 标注 Apache-2.0，源码头部另有用途限制
   * - `KSDIY S31 4.3 BSP <https://components.espressif.com/components/kevincoooool/ksdiy_s31_43_bsp/versions/0.1.0/readme>`__ v0.1.0
     - 板卡源码
     - 源自 OSPTEK 的 480×800 ST7102 面板初始化表
     - Apache-2.0 AND CC-BY-4.0
   * - `esp_lcd_touch_st7123 <https://components.espressif.com/components/espressif/esp_lcd_touch_st7123/versions/1.0.2/readme>`__ v1.0.2
     - Component Registry
     - Ledong Max S31 的 ST7123 触摸驱动
     - Apache-2.0
   * - `rc522 <https://components.espressif.com/components/abobija/rc522/versions/4.0.1/readme>`__ v4.0.1
     - Component Registry
     - Ledong Max S31 的 MFRC522 RFID 读卡器驱动
     - Apache-2.0
   * - `esp_codec_dev <https://components.espressif.com/components/espressif/esp_codec_dev/versions/1.6.2/readme>`__ v1.6.2
     - Component Registry
     - Ledong Max S31 的 ES8390 音频编解码驱动
     - Apache-2.0
   * - `esp_audio_codec <https://components.espressif.com/components/espressif/esp_audio_codec/versions/2.5.0/readme>`__ v2.5.0
     - Component Registry
     - Ledong Max S31 的 Opus 编解码器
     - Espressif Modified MIT，仅限乐鑫产品；详见组件 LICENSE
   * - `esp_audio_simple_player <https://components.espressif.com/components/espressif/esp_audio_simple_player/versions/1.0.0~2/readme>`__ v1.0.0~2 与 GMF audio、core、I/O 和 FFT 组件
     - Component Registry
     - Ledong Max S31 音频播放管线及格式转换，包括 esp_asrc、esp_audio_effects 和 esp_muxer
     - Espressif Modified MIT，仅限乐鑫产品；详见各组件 LICENSE
   * - `esp-sr <https://components.espressif.com/components/espressif/esp-sr/versions/2.6.0/readme>`__ v2.6.0
     - Component Registry
     - Ledong Max S31 语音处理组件
     - Espressif MIT，仅限乐鑫产品；详见组件 LICENSE
   * - `esp_xiaozhi <https://components.espressif.com/components/espressif/esp_xiaozhi/versions/0.2.0/readme>`__ v0.2.0 及其 MCP、WebSocket 和 MQTT 依赖
     - Component Registry
     - Ledong Max S31 的小智协议与传输
     - Apache-2.0；详见各组件许可证文件
   * - `cjson <https://components.espressif.com/components/espressif/cjson/versions/1.7.19~2/readme>`__ v1.7.19~2
     - Component Registry
     - ESP-SR 和小智使用的 JSON 支持
     - MIT
   * - `qmi8658 <https://components.espressif.com/components/waveshare/qmi8658/versions/2.0.2/readme>`__ v2.0.2
     - Component Registry
     - Ledong Max S31 的 QMI8658 运动传感器驱动
     - 包内许可证文件为 Apache-2.0
   * - `spl06 <https://components.espressif.com/components/ningzixi/spl06/versions/0.1.0/readme>`__ v0.1.0
     - Component Registry
     - Ledong Max S31 的 SPL06 气压和温度传感器驱动
     - MIT
   * - `ESP-IDF <https://github.com/espressif/esp-idf>`__
     - 外部 SDK
     - 构建系统、驱动和媒体组件
     - Apache-2.0
   * - `NanoTrack V2 预训练模型 <https://github.com/HonglinChu/SiamTrackers/tree/248663fde6bf7c40190cf10ee396d5662919ecd3/NanoTrack/models/nanotrackv2>`__
     - ``models/nanotrack_v2``
     - 本地量化的单目标追踪模型资源
     - 上游 NanoTrack 提供 Apache-2.0 文本；权重独立条款尚未核实，见目录内 README 和来源清单

如何理解许可证
--------------

仓库顶层的 ``LICENSE`` 适用于 ESP-VISION 自有代码，但不会覆盖第三方许可证：

- 第三方文件继续由其原始许可证授权，并保留原始版权与许可证头；
- 同一个目录可能包含不同许可证，例如 ``imlib`` 主要为 MIT，而 ``apriltag.c`` 为 BSD-2-Clause；
- Apache-2.0、MIT 和 BSD 等宽松许可证通常允许组合分发，但仍需履行保留版权、许可证文本和声明等条件；
- 某些乐鑫组件使用带产品范围条件的许可证。例如当前 ``esp_new_jpeg`` 许可证文本限定用于乐鑫产品，不能只根据名称将其视为无附加条件的通用 MIT；
- 商标权、专利权、模型文件和数据集可能有独立条款，不能从源码许可证自动推导。

发布源码或固件前，至少应检查：

#. 仓库顶层 ``LICENSE``；
#. 每个 Git submodule 的 ``LICENSE``；
#. 所选构建生成的 ``managed_components/*/LICENSE``；
#. 被修改或新增源文件的 SPDX 标识、许可证头和版权声明；
#. 模型、字体、测试图片等非代码资产的来源和使用条款。

OpenMV 与 GPL 代码路径
----------------------

OpenMV 上游并非所有可选算法都采用相同许可证。ESP-VISION 在 ``micropython.cmake`` 和 ``components/imlib/CMakeLists.txt`` 中设置 ``OMV_NO_GPL=1``，不编译 OpenMV 中受 GPL 条件控制的代码路径。这个开关只说明当前默认构建排除了这些代码，不应被理解为对任意新增文件许可证的自动判定。

修改 ``imlib`` 功能开关、同步 OpenMV 上游代码或加入新算法时，必须逐文件检查许可证；不要仅根据文件所在目录推断许可证。

增加第三方代码
--------------

向 ESP-VISION 增加第三方包或源文件时：

#. 固定可复现的版本或提交；
#. 逐文件确认许可证及其与项目分发方式的兼容性；
#. 保留上游版权、SPDX 标识、许可证文本和必要的 NOTICE；
#. 在本清单中记录来源、版本、本地路径、用途和许可证；
#. 确认构建开关确实排除了不准备分发的代码，而不是仅在文档中声明；
#. 许可证不清楚或存在商业发布约束时，在合入前完成法律审查。

二进制上传原生测试通过 PSA 测试替身使用系统 OpenSSL 3 libcrypto（Apache-2.0）作为 SHA-256 对照；仅用于主机测试，不链接到固件，也不随 npm 分发。固件使用 ESP-IDF PSA Crypto。

Labplus 离线手册使用 Sphinx 和 ``sphinx-rtd-theme`` 3.1.1（MIT）。主题许可随生成的网站一同分发。
