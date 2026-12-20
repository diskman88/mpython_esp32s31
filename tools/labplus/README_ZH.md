# Labplus 固件开发指南

[自托管部署、插件升级与模型核对](release/README.md)

[English](README.md) · [Windows 安装与编译](../windows/README_ZH.md) · [模型与推理](ML_ZH.md) · [公共驱动清单](../../modules/labplus/README.md)

供固件开发者和仓库内的编程助手使用。以 `LABPLUS_LEDONG_MAX_S31` 为例。新板先确认目标芯片、IDF 版本、Flash 分区、PSRAM、原理图和板上实际安装的器件。公共源码可复用，每块板的能力须单独验证。

## 从需求定位文件

| 需要改什么 | 从哪里开始 | 约定 |
| --- | --- | --- |
| 板型、总线、屏、触摸、codec | `boards/<BOARD>/bmgr/`、`boardconfig.h`、`port/` | 用 Board Manager 的 YAML 和初始化代码描述接线、地址、供电和时序。调整板级 sdkconfig 时检查构建生成的最终配置。 |
| 选择模块 | `boards/<BOARD>/board.cmake`、`manifest.py` | 前者选 C/C++ 功能，后者逐项冻结 Python。`modules/labplus/` 是源码目录，板上直接 `import sht20`。 |
| 可复用 Python 驱动 | `modules/labplus/<器件>.py` | 构造函数接收总线或原生 GPIO。需要协议、单位换算或时序时再写驱动。板载实例由板内 `mpython.py` 延迟创建。 |
| 原生功能 | `modules/py_*.c`、`modules/py_*.cpp`、`platform/` | 绑定转换 Python 对象，平台层负责算法、硬件和生命周期。`stubs/` 仅供编辑器和接口检查。 |
| 数据和使用方式 | `models/`、`example/`、`docs/{en,zh_CN}/` | 示例给出真实文件路径、接线、资源释放和失败条件。模型按需放入设备文件系统。 |
| 用户可见能力 | [知识库维护说明](../../knowledge/README.md) | 同步板型清单、依赖、示例和硬件约束。以实际构建产物校验，仓库内开发工具和个人环境独立维护。 |

## 添加板子或同步乐鑫更新

1. 从相同主控且总线相近的板开始，在 `boards/<BOARD>/` 定义板级文件。核对 `idf_ext.py` 的支持范围、`overlay/component_yml/` 的依赖条件、`port/mpconfigboard.cmake` 的默认配置链和分区。不要直接复制 S31 的 LCD 补丁、ADC、引脚号和内存参数到 S3 或 P4。
2. 复用 Labplus 组件时，先在 `board.cmake` 选择 `ESP_VISION_ENABLE_GC0328`、`ESP_VISION_ENABLE_RFID`、`ESP_VISION_ENABLE_AUDIO` 等，再引入 `cmake/labplus.cmake`。该文件在 Board Manager 生成前登记依赖，公共 `micropython.cmake` 创建平台目标后调用 `esp_vision_configure_board_modules()`。语音和小智依赖音频。单独确认组件清单、Kconfig、模型分区、Python 辅助文件是否满足依赖。实验性 LVGL 仍限制板型。
3. 使用这套软复位清理时，在 `boardconfig.h` 将 `ESP_VISION_BOARD_SOFT_RESET` 定义为 `esp_vision_labplus_soft_reset`。在 `platform/labplus_reset.c` 依次退出已启用的 LVGL、停止已加载的 STM8 电机、关闭板载 RFID 和清理音频。此时 VM 和 I²C 仍可用。新驱动应允许重复释放，并处理只完成一半的初始化。
4. 使用独立的构建目录，只编译当前目标。不要手改 `managed_components`、生成的 Board Manager 文件或 `build/micropython`。优先用板级配置、公共组件和 `overlay/micropython/`。检查锁定的子模块版本和 IDF 补丁是否仍适用。
5. 更新上游前确认工作区和子模块状态，单独保存未提交工作。以下命令只比较已获取的两个提交。另查 `git diff` 和未跟踪文件。先看依赖、子模块和板级生成，再看 `machine_i2c.c` 总线所有权、`py_image.c` 图像 API、`platform/main.c` 清理时序、显示和存储挂载。双方新增同名文件时逐项对照行为。无文本冲突也要编译和实测。

```powershell
git status --short --branch
git submodule status --recursive
$Upstream = Read-Host '输入已获取的乐鑫分支或提交'
$Base = git merge-base HEAD $Upstream
if ($LASTEXITCODE) { throw '未找到共同祖先' }
git diff --stat "$Base..$Upstream"
git diff --stat "$Base..HEAD"
```

## 外设与资源归属

- 用户说 `P0` 时按本板 `mpython.PIN_MAP["P0"]` 转换一次。S31 的 `P0` 对应 GPIO42。数字、`IO24`、`GPIO24` 使用原生编号。查明复用和输入输出限制后，直接用 `machine.Pin`、`machine.ADC`、`machine.PWM`。
- S31 的 `mpython.i2c()` 复用 I²C0，SCL 为 GPIO24（P19），SDA 为 GPIO25（P20）。勿重配或释放共享总线。额外器件遇到地址冲突可选空闲引脚上的 `machine.I2C(1, scl=..., sda=...)` 或 `machine.SoftI2C`。确认上拉、电平、频率和驱动所需方法。仅由创建者释放私有总线。
- 板载六轴、光线、气压、磁力计和电机控制器分别使用 `QMI8658`、`LTR308`、`SPL06`、`MMC5603` 和 `STM8`。从 `mpython` 取默认实例，外接时传入自己的总线。六轴换量程后等新数据就绪，再检查静止时合加速度接近 1 g。电机实转需先确认机械安全。
- RFID 使用同一 `rfid.Reader`，板载通过 `mpython.rfid`，外接指定支持的硬件 I²C 和地址。音频走公共 `audio`，由 Board Manager 配置 ADC/DAC、I²S 和 codec，控制总线重试限于 `platform/audio_i2c.c`。检查播放、暂停、恢复、录音回放和反复关闭，出现 I²C 读写错误时同时检查供电、时钟、地址和共享总线负载。
- GC0328 公共代码在 `platform/sensors/gc0328/`，板级 `camera.c` 负责接线与采集适配。`sensor.reset()` 失败先查摄像头是否安装、排线、供电、时钟及传感器 ID。可先用静态图片独立验证推理和显示。

## 屏幕、音频与性能

| 需求 | 选择和检查 |
| --- | --- |
| 相机叠框、图片、二维码 | `sensor.snapshot()` 或 `image.load()` 得到图像，画好后调用 `lcd.write(img)`。可用 `img.flush()` 送预览。`image.load` 使用共享 `modules/_image_codec.py`，先查路径、PNG 位深或 JPEG 是否为基线格式。 |
| 控件、触摸、播放器 | `lvgl_port.init()` 后由 LVGL 管屏。预览用 `lvgl_port.flush()`。相机嵌入 UI 使用画布，保持底层缓冲有效。 |
| 切换和重跑 | 先查 `display.owner()`。同一块屏一次只保留一个所有者。用 `finally` 调用原所有者的 `lcd.deinit()` 或 `lvgl_port.deinit()`。验证首次启动、重复开关、两种路径互换和软复位。 |
| 抓屏正确、实屏错位 | 用边缘色条和刻度比较冷启动与多轮重开，观察是否跨行或累积。软件帧看不到总线时序。S31 的两个 IDF 补丁分别处理 PARLIO VSYNC 和关闭时停止 DMA、清队列。 |
| LVGL 与 GMF 同用 | 分别先初始化 UI 和音频，测空闲、播放、录音及关闭后的内部 RAM 最大连续块和 PSRAM。S31 的 `sdkconfig.s31_ledong_max` 将 `SPIRAM_MALLOC_ALWAYSINTERNAL` 设为 0，`SPIRAM_MALLOC_RESERVE_INTERNAL` 设为 65536。显式内部或 DMA 分配仍有限制。先排查任务栈、DMA 和碎片，勿仅按总空闲量判断。 |

## 无线功能与固件空间

乐动掌控Max 的 `port/mpconfigboard.h` 开启 MicroPython BLE 和 ESP-NOW。`port/mpconfigboard.cmake` 加载 NimBLE 默认配置。`port/sdkconfig.s31_ledong_max` 保留静态 GATT 计数，匹配当前 MicroPython 初始化顺序。`board.cmake` 对蓝牙组件使用 `-Os`。`platform/espnow_idf6.h` 只用于当前 ESP-NOW 绑定。IDF 6 按对端设速，本绑定仅使用默认速率，旧的全局 `config(rate=...)` 会报不支持。升级 MicroPython 后检查能否移除该适配。

发布前检查最终应用能否装入 `port/partitions-16MiB-esp-vision.csv` 的 `factory` 分区。BLE 需核对广播和扫描接口，ESP-NOW 要同时检查冻结的 `espnow` 和原生 `_espnow`。单板能验证初始化、超时和释放。无线收发还需要兼容对端。

## 验证与交付

从 [Windows 指南](../windows/README_ZH.md) 加载环境。核对目标、构建日志第一处错误、应用大小和分区表。运行相关主机测试及 `python tools/ci/check_repository_hygiene.py`，检查两种语言的文档和示例。用 USB-Serial-JTAG 或经检查的 OTG 路径只更新匹配的应用。先确认设备身份和存储挂载，避免在存储错误时格式化。实机按“单功能、组合、关闭重开、软复位”检查，区分软件输出和实物效果。发布前按 [仓库规则](../../AGENTS.md) 审查暂存差异与变更日志。构建、日志和临时脚本留在仓库外的 `ESP_VISION_WORK_DIR`。
