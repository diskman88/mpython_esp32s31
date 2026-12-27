# Labplus 产品资料维护指南

乐动掌控V2、乐动掌控2.0、乐动掌控二代均对应 `LABPLUS_LEDONG_V2_S3`，固件前缀为 `labplus_ledong_v2`。

在 `list_boards` 的 `query` 参数中输入掌控板3.0、掌控板V3、mpython_v3 或 mpython v3，可查到 `LABPLUS_MPYTHON_V3_S3`。产品别名维护在板级 `knowledge/board.json` 的 `aliases` 数组。别名用于查找，编程和固件匹配使用返回的完整板型 ID 与版本号。该板发布文件名前缀为 `labplus_mpython_v3`。

网站和智能体使用同一份生成数据。产品维护人员更新源资料，开发人员维护接口声明和示例规则。生成目录放在仓库外，不提交 HTML、知识包、构建缓存或本地配置。

## 在新电脑继续维护

使用 Git 检出包含 Labplus 修改的分支。下文以 Windows PowerShell、Python 3.11 和 Node.js 24 为例。在已有仓库中先检查 `git status`，保留本地修改。以下初始化命令均从仓库根目录运行。只做文档预览无需连接开发板或安装 ESP-IDF。

```powershell
git submodule update --init lib/micropython
git -C lib/micropython submodule update --init lib/micropython-lib
$env:ESP_VISION_WORK_DIR = Join-Path $HOME 'esp-vision-work'
$work = $env:ESP_VISION_WORK_DIR
New-Item -ItemType Directory -Force $work | Out-Null
py -3.11 -m venv "$work/docs-env"
$python = Join-Path $work 'docs-env/Scripts/python.exe'
& $python -m pip install -r tools/ci/mcp/labplus/requirements.txt
npm --prefix host/knowledge-mcp ci --ignore-scripts --no-audit --no-fund
```

### 安装 Codex 技能

[知识库维护技能](../host/labplus-plugin/skills/labplus-knowledge-maintainer/SKILL.md) 负责修改资料和生成站点。[开发板编程技能](../host/labplus-plugin/skills/labplus-development/SKILL.md) 负责按板型查询 API 和接线。下面只复制缺少的技能。若有同名目录，先比较本地修改，再决定是否更新。

```powershell
$codexHome = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME '.codex' }
$skills = Join-Path $codexHome 'skills'
New-Item -ItemType Directory -Force $skills | Out-Null
foreach ($name in 'labplus-knowledge-maintainer','labplus-development') {
    $dest = Join-Path $skills $name
    if (!(Test-Path $dest)) {
        Copy-Item -Recurse -LiteralPath "host/labplus-plugin/skills/$name" -Destination $dest
    }
}
```

重新打开 Codex 会话，在当前仓库输入以下请求即可开始。即使尚未安装 Skill，也可以直接让 Codex 阅读仓库中的 `SKILL.md`。

> 使用 $labplus-knowledge-maintainer，核对 LABPLUS_LEDONG_MAX_S31 的板级资料，生成中文手册并验证 MCP 查询，报告未由构建证实的项目。

### 先生成源码预览

继续使用前面的 PowerShell 会话。每次生成使用新目录，避免旧页面和库存清单残留。预览版本仅用于核对内容，不能代替设备的真实版本。

```powershell
$preview = Join-Path $work ("preview-" + (Get-Date -Format 'yyyyMMdd-HHmmss'))
$site = Join-Path $preview 'wiki'
$version = 'dev-' + (git rev-parse --short HEAD)
& $python -X utf8 -B tools/ci/mcp/labplus/build.py --version $version --out $site
& $python -X utf8 -B tools/ci/mcp/labplus/test_build.py
node host/knowledge-mcp/scripts/check-labplus.mjs "$site/labplus.json"
$folder = Join-Path $site 'LABPLUS_LEDONG_MAX_S31/standard'
& $python -X utf8 -B tools/ci/mcp/labplus/manual.py --folder $folder --out "$preview/manual"
```

打开 `$preview/manual/index.html` 查看带 Labplus 主题的 Sphinx 手册，打开 `$site/index.html` 查看交互式 Wiki。若需要真实固件清单，按下文“从固件构建生成 Python API 清单”重新生成，再将“接入 Codex”中的服务指向新生成的 `labplus.json`。新电脑需单独注册服务。技能文件不会自动启动 MCP，官方插件也不会自动读取本地知识包。

| 工作目标 | 主要输入 | 检查结果 |
| --- | --- | --- |
| 维护固件 API | 板级实现、冻结清单、`.pyi`、实际应用构建 | `python-api.json` 与 `api-review.csv`，区分导出成员与待核对项 |
| 维护能力 | 官方板型模型、`hardware.json`、能力识别和依赖规则 | `capabilities.json`，缺少外设时关联接口与示例应同步收窄 |
| 让 Agent 编程 | 板级公开 API、模块绑定、接线和示例 | Labplus 服务读取 `labplus.json`，官方单包服务读取 `mcp-pack.json` |
| 让人查阅和学习 | 产品资料、官方章节、教学说明、API 签名及示例 | Sphinx 手册与交互式 Wiki，桌面和手机均可阅读 |

## 多台电脑交替工作

以同一 GitHub 分支的最新提交为准。首次检出使用 `git clone --branch <分支名> <仓库地址>`，进入仓库后按上一节安装。仓库副本可能同时配置官方上游和自己的远端，先用 `git branch -vv` 确认当前分支跟踪的是准备协作的仓库。以下命令假设已设置正确的同名跟踪分支。

### 开始工作

```powershell
git status --short --branch
git branch -vv
git fetch --prune
git rev-list --left-right --count 'HEAD...@{upstream}'
```

最后两个数字依次是本地独有提交数和远端独有提交数。工作区干净且只有远端领先时，运行 `git pull --ff-only`。如果两个数字都大于零，先用 `git log --oneline --left-right 'HEAD...@{upstream}'` 核对双方修改，再合并并测试。不要覆盖另一台电脑的提交。遇到本地未提交文件先保留并检查，Git 不会自动同步工作区和 stash。

同步后执行 `git submodule update --init lib/micropython`。需要编译固件时按仓库构建指南初始化其余依赖。用 `git log -3 --oneline` 和相关 GitHub issue 了解当前进度。若维护 Skill 有更新，以仓库内版本为准。重新生成本机 Wiki 和知识包，重启读取旧包的 MCP 服务，并核对板型及版本。

### 切换到另一台电脑前

1. 用 `git status --short` 检查新增、修改和删除的文件。按任务明确选择源码、资源、可复用测试和文档，检查 `git diff --cached --name-status` 与 `git diff --cached`。按仓库约定更新变更日志、运行测试和 `python tools/ci/check_repository_hygiene.py`。
2. 经授权提交并执行 `git push`。用 `git fetch` 后的 `git rev-list --left-right --count 'HEAD...@{upstream}'` 确认两边均为零，再核对 `git status --short`。若推送被拒，先获取远端更新，禁止强推覆盖。
3. 在提交说明中写清实现内容。未完成事项和待验证问题可记录在关联的 GitHub issue，涉及外部发送时先确认授权。聊天历史、本地安装的 Skill、串口、凭据、ESP-IDF 环境、构建缓存与设备上的文件不会随 Git 同步。

## 先找对目录

下文的板级根目录是 `boards/LABPLUS_LEDONG_MAX_S31/knowledge/`。换板时只替换板型 ID。每块板必须有自己的 `board.json`。

| 资料 | 放在哪里 | 怎么展示 |
| --- | --- | --- |
| 正面、背面、接口特写 | 板级目录 `photos/` | 在 `board.json` 的 `photos` 中登记。第一张作封面，全部进入产品资料 |
| 原理图、尺寸图、板级接线图 | 板级目录 `schematics/` | 在 `resources` 中登记 PDF 和适用 PCB 版本 |
| 产品手册、装配指南 | 板级目录 `manuals/` | 在 `resources` 中登记 PDF |
| 通用器件规格书 | 仓库根目录 `knowledge/parts/<型号>/` | 在各板的 `resources` 中引用同一份文件，或直接给出原厂 HTTPS 链接 |
| 使用教程、常见问题 | 板级目录 `guides/zh_CN/*.md` 和 `guides/en/*.md` | 同名文件共享主题 ID，自动进入 Wiki 和 MCP。仅在这里放可发布的文章 |
| 硬件清单、配置、首个实验 | 板级目录 `board.json` | 定义板型、运行条件、外设与接口、首页提示 |
| 复用的编程示例 | `example/` | 在 `knowledge/rules.json` 的 `examples` 中登记源文件和适用条件 |
| API 参数和语义 | `stubs/<模块名>.pyi` | 使用紧贴声明的 `#:` 注释。开发板特殊限制放进 `overrides` |
| 长篇双语说明 | `docs/{en,zh_CN}/target-support/` | 在板级 `guides` 列出不含语言、扩展名的页面 ID |

文件名用英文字母、数字、短横线或下划线。用文件名记录适用的 PCB 修订版。仅收录能公开分发的材料，移除用户照片、凭据和私人信息。第三方资料授权不明确时保留原厂链接。PDF 和照片只有显式登记后才会被复制。不要将设计源文件、内部 BOM、调试记录放进发布目录。

## 能力、模块与驱动

| 维护对象 | 资料位置 | 含义 |
| --- | --- | --- |
| 公共能力 | [capabilities/catalog.json](capabilities/catalog.json) | 定义能力 ID、名称与分类。允许多个产品使用，未声明的板型状态为未知。 |
| 自动识别 | [capabilities/rules.json](capabilities/rules.json) | 公共 API、构建符号、库、接口与前置能力条件。 |
| 板级硬件与差异 | [hardware.json](../boards/LABPLUS_LEDONG_MAX_S31/knowledge/hardware.json) | `peripherals` 登记板载器件和调用入口，`hardware` 声明其他硬件，`absent` 表示未装配，`unsupported` 表示明确不支持。`private` 只定义本板能力，`overrides` 可替换具体识别条件。 |
| 公共外接模块教程 | `modules/<id>/guides/{zh_CN,en}/<id>.md` | 仅在本板固件支持对应模块时加入 Wiki 和 MCP。示例使用主控的引脚映射，例如 [AI摄像头4.0](modules/k230/guides/zh_CN/k230.md)。 |
| 外接模块 | [modules/](modules/) 下每个型号的 `module.json` | `provides` 定义可实现的功能。`interface` 指定总线或信号类型。`signals` 是所需的独立信号数，I²C 使用共享双线总线。`address` 是十进制默认地址。 |
| 模块与主控关系 | [modules.json](../boards/LABPLUS_LEDONG_MAX_S31/knowledge/modules.json) | 逐板指定 `genericIO`、`occupiedAddresses`、驱动、调用入口和电气核实状态。只有已登记且通过配置、接口和 API 筛选的组合进入外接列表。 |
| 代码与复用边界 | [公共驱动指南](../modules/labplus/README.md) | 区分公共协议、上游库、板级适配和板载专用驱动。 |

音频由公共 `audio` 模块提供。板型在 `board.cmake` 中启用 `ESP_VISION_USE_BOARD_MANAGER` 和 `ESP_VISION_ENABLE_AUDIO`，在 `manifest.py` 冻结 `modules/_audiofile.py`，并在 `SDKCONFIG_DEFAULTS` 中加入 `boards/sdkconfig.esp_vision_audio`。使用支持该目标的 ESP Audio Codec 和 ESP Audio Simple Player 组件。按需启用 `ESP_VISION_ENABLE_AUDIO_SPEECH`（ESP-SR）和 `ESP_VISION_ENABLE_XIAOZHI`。当前 release6.1 组件清单仅为 ESP32-S31 选择这些依赖，移植到其他芯片时先核实组件兼容性和清单。

在 `bmgr/board_devices.yaml` 声明 `audio_dac` 和/或 `audio_adc`，设置 `init_skip: true` 并配置芯片、地址和增益。在 `bmgr/board_peripherals.yaml` 配置对应总线和引脚，在 `bmgr/sdkconfig.defaults.board` 启用相应驱动。需要带语音应答的识别时，录放通道须能同时打开。在 `knowledge/hardware.json` 中按实际硬件登记 `audio.playback` 和 `audio.record`。公共 API 由构建开关和编译结果识别。

六轴、光照、磁场、气压和电机电源控制器的公共类位于 `modules/labplus/`，按芯片名在板型 manifest 中选用。板载实例由 `mpython` 提供默认 I²C 总线。知识库按实际装配在 `hardware.json` 登记板载 API，电池电压和直流电机使用独立能力 `power.battery_voltage` 和 `motor.dc`。仅冻结公共类不代表该板已经装配相应器件。

[MFRC522](modules/mfrc522/module.json) 可作为板载器件和外接模块。[启用公共驱动](../modules/labplus/README.md)后，构建工具从 `ESP_VISION_ENABLE_RFID` 识别原生绑定。外接时在板型 `knowledge/modules.json` 中登记 `mfrc522`，使用 `driver: rfid` 和 `api: rfid.Reader.uid`。`hardwareI2cOnly: true` 禁止为此模块分配软件总线。只有实际集成读卡器的板型才在 `hardware.json` 声明板载 `rfid.mfrc522` 和对应 API，并在 `occupiedAddresses` 预留地址。只接外部读卡器时不需要板载声明。

例如距离测量有 [I²C 超声波](modules/bluebit-ultrasonic/module.json) 和 [HC-SR04](modules/hcsr04/module.json) 两个实现。先按功能找候选，再根据具体型号选择驱动。兼容性与默认板型无关。多个插座共享 I²C0 时，同一地址仍会冲突。已知占用可传给 MCP 的 `find_available_ports` 和 `check_resource_conflicts`。检查按整只插座预留，不读取实时设备，不探测接线、波特率、电源负载或电平。启用电气核实前请确认具体模块版本和所有列出的候选口。

丝印映射只维护在各板 `mpython.py` 的 `PIN_MAP` 字典，使用字符串键和原生 GPIO 整数值。生成器静态读取该表并对照本板 `knowledge/gpio.json` 校验。MCP 的 `resolve_pin`、`check_pin_capability`、`check_pin_conflicts` 和 `occupiedPins` 接受 P 标签或原生数字、IO、GPIO 写法。明确的 P 标签只解析一次，数字永远是原生 GPIO。未知标签不能猜测，保留脚只用于其登记用途。普通数字 IO、模拟输入和 PWM 直接使用 `machine` 模板。温度换算、模块阈值和串口协议等处理放入公共驱动。

在每块板的 `knowledge/gpio.json` 单独登记 I²C 接线。固定插座用 `bus` 和对应引脚的 `roles` 标明 `scl`、`sda`。若 `mpython.i2c()` 提供默认总线，用顶层 `defaultI2cBus` 指向它。可复用的双 GPIO 插座可声明 `i2cRoute`，例如乐动掌控Max 的 GPIO42/43 使用 `{"controller":1,"scl":42,"sda":43}`。按本板硬件确认控制器、原生 GPIO 和驱动传参能力。两脚须支持输入和输出，且都未保留。未声明的板型不推断替代接法。多个插座可列出同一控制器的备选引脚，同时只能启用一组。

`find_available_ports` 接受 `occupied`（模块和插座）和 `occupiedPins`（其他已占用的 GPIO 数字）。优先选固定插座，遇到地址或引脚冲突时按 `recommendedPort` 在 `i2cRoutes` 查询总线、SCL、SDA 和初始化表达式。若 `reuse` 为真，复用已有总线实例。没有可用接法时返回空列表。接线前用 `check_resource_conflicts` 核对完整方案，另行核对线序、上拉和电平。

确认该组引脚支持开漏后，可在 `i2cRoute` 内加 `"softI2c": true`。软件总线按引脚对独立分配，构建版还会检查 `machine.SoftI2C` 导出。查询时省略 `softI2c` 会优先分配硬件总线，传 `true` 仅选软件总线，传 `false` 仅选硬件总线。把结果中的 `port` 和 `softI2c` 一并传入后续占用及冲突检查。

新增模块时先填写公共模块文件，再在实际支持的板型中加入绑定。公共能力名必须已登记，驱动须出现在冻结清单、上游依赖或板级模块中，入口必须能解析。模块的公共定义可以由未声明该模块的板型共享，不会自动授予该板支持状态。没有实体模块时可运行离线测试，不能把测试结果当成电气兼容证明。

## 放入照片和 PDF

例如把照片保存为 `photos/front-v1.webp`，原理图保存为 `schematics/ledong-v1.pdf`。在板级 `board.json` 中编辑已有数组，保留原有条目。下列是填写示范，只有拿到对应文件后才能添加。

```json
{
  "photos": [
    {"file": "photos/front-v1.webp", "alt": "开发板正面 · PCB V1", "credit": "Labplus"}
  ],
  "resources": [
    {"kind": "schematic", "name": "原理图 · PCB V1", "source": "Labplus", "file": "schematics/ledong-v1.pdf"},
    {"kind": "manual", "name": "产品手册", "source": "Labplus", "file": "manuals/user-guide-v1.pdf"},
    {"name": "共享器件规格书", "source": "原厂及授权说明", "file": "parts/part-number/rev-a.pdf"},
    {"name": "主控规格书", "source": "Espressif", "url": "https://documentation.espressif.com/esp32-s31_datasheet_en.pdf"}
  ]
}
```

以 [乐动掌控Max 板级清单](../boards/LABPLUS_LEDONG_MAX_S31/knowledge/board.json) 为例，产品外观图放入 `photos` 数组，接口标注图在 `resources` 中登记为 `pinout`。本地接口图片会在产品概述、引脚与接口定义和产品资料页展示，无需再次放入 `photos`。在板级 `knowledge/gpio.json` 的 `connectors` 登记扩展口位置和线序，在 `product.interfaces` 补充其余接口，便于 MCP 的 `get_wiring` 查询。

照片支持 JPG、PNG、WebP。优先横向清晰图，正反面分开，接口方向一致。没有照片时，封面根据当前板型的外设自动生成功能图，不标注物理位置。资料的 `url` 与 `file` 二选一。资源文件名包含内容摘要，更新资料不会沿用旧缓存。

## 维护产品介绍

在板级清单的 `product` 中填写 `features`（核心能力）、`levels`（学习阶段）、`lessons`（教学场景）、`specs`（规格）、`interfaces`（接口）和 `mechanical`（机械信息）。每项用名称和说明组成键值对。图片仍在 `photos` 中登记。产品介绍由板级资料维护，增删硬件时也要核对这些文字。

板级 `knowledge/gpio.json` 的每个引脚记录 GPIO、数字功能、模拟通道、PWM、复用功能和电压说明。ADC 校准范围、推荐工作电平、供电电压和绝对最大额定值应分别确认。网页生成的 SVG 只展示功能映射，按实物方向标注的高清图请另外登记。

将下列条目按需加入 `resources`。填写真实版本和相对路径。图纸支持 PDF、PNG、JPEG、WebP，模型支持 STEP、STP、STL、3MF。板级文件也可以通过 `url` 引用 HTTPS 下载地址。产品介绍和产品资料共用同一条登记。

```json
[
  {"kind":"pinout","name":"接口位置图 · PCB V1","source":"Labplus","file":"schematics/pinout-v1.png"},
  {"kind":"dimensions","name":"尺寸与孔位 · PCB V1","source":"Labplus","file":"schematics/dimensions-v1.pdf"},
  {"kind":"model","name":"整板 3D 模型 · PCB V1","source":"Labplus","file":"models/board-v1.step"}
]
```

原理图标记为 `schematic`，手册标记为 `manual`，器件规格书标记为 `datasheet`。未标记的资源归入器件规格书。

## 增加教程和示例

教程首行是 `# 标题`。正文可用段落、二级标题、简单列表、行内代码和围栏代码块。模板只渲染这部分 Markdown，不执行 HTML。推荐按“准备器件、接线、程序、预期现象、排错、停止与清理”的顺序编写。简易教程对当前板所有配置可见。特定配置的代码请注册为受条件限制的示例。

例如把以下对象加入 `knowledge/rules.json` 的 `examples` 数组，并创建对应的 Python 源文件。

```json
{
  "id": "button_demo",
  "path": "example/06-Peripherals/Sensors/button_demo.py",
  "title": "读取按键 A",
  "description": "按下返回 1，松开返回 0。",
  "requires": {
    "boards": ["LABPLUS_LEDONG_MAX_S31"],
    "capabilities": ["button.a"],
    "modules": ["mpython"],
    "symbols": ["mpython.button_a.status"]
  }
}
```

可用 `targets`、`boards`、`profiles` 限制适用范围，每个字段内部取任意匹配，各字段之间必须全部满足。`capabilities`、`modules`、`symbols` 要求列出的每项都存在。`excludeBoards` 显式排除板型。`files` 和 `external` 表示运行时需要的板上文件和外接器件，不能当作已安装。通用实验可以省略 `boards`，但依赖物理接线、板型编号或特殊布局时保留板型限制。相同代码只存一份。

### 让手册、Wiki 和 AI 只提供本板示例

1. 在 `rules.json` 为每个实验指定唯一 `id` 和程序 `path`。可跨板复用的实验按实际依赖声明，写死 GPIO、板载器件或分区路径的实验显式列出已适配的 `requires.boards`。相同主控不代表接线相同。`requires.accessories` 中的每个 ID 都必须有本板可用的驱动或接口。`observe` 写可观察的结果，`change` 给出一个可尝试的改动。
2. 在 `wiki-topics.json` 的一个主题中加入实验编号。通用 I/O 模板用 `io:模块ID`。教程用 `[标题](example:实验编号)` 链接，嵌入完整代码使用语言标记为 `example` 的围栏，内容只写一个编号。禁止在公共 API 说明里另贴未经板型验证的程序。乐鑫资料入口放在 `esp-vision-resources` 或相关主题的 `links`。
3. 使用 `--firmware-build` 和目标配置分别出包。每个 `<板型>/<配置>/examples.zip` 按主题提供单独的 `.py` 文件和带准备条件的索引。构建清单会校验导入模块与符号，隐藏缺失依赖的实验、空分类、失效链接和对应代码。`modelStorage` 为 `flash` 的共享示例导出时将 `/sdcard/` 改为 `/flash/`，同步维护 `requires.files`。素材和连线条件由用户实际准备。源码预览只用于维护，不能代替发布包。
4. 用 `check-labplus.mjs` 核对查询结果。在变更驱动或配置后，额外用一个缺少相关能力的固件验证列表、搜索、按编号读取和教程均不返回对应程序。查看本板手册与 Wiki 时检查实验编号、准备条件和预期结果。相同版本号的本地构建可能不同。已知应用二进制文件的 SHA-256 时，在 MCP 查询中传入 `appSha256`，避免误用同版本的另一份清单。

### 编写 API 页的配套讲解

`api-guides.json` 为每个模块列出顺序。`text` 写原理和注意事项，`section` 引入已检查的官方中文 API 章节，空字符串选择第一节前的引言。`example` 按实验编号读取本板代码和准备条件。`requiresExamples` 可以把一段说明绑定到所列实验，缺少任意一项时隐藏整段。板型专用章节须检查引脚、存储路径和固件接口，避免引用其他板型的示例。未单独配置的模块只提取官方说明和表格。示例代码统一维护在 `example/`。

### 机器学习示例

从当前固件查询 `ai.espdl`、`ai.tflite`、身份比对所需的 `ai.face_recognition`、所需方法与 `camera`，区别推理运行时、模型文件和硬件。模型按需复制，列出所有 `requires.files` 和外接器件。把示例 ID 加入 `wiki-topics.json` 的 `inference` 组。该组通过 `guide` 引用板级中英文 `model-selection` 教程，通过 `apiTopic` 复用 AI 推理的官方资料链接。中文教程同时进入 Sphinx 实验章节，正文使用段落、二级或三级标题、单行列表、表格及 HTTPS 链接。用 `[示例名](example:示例ID)` 链接同组的独立实验，未通过依赖检查的实验不会生成入口。在独立的 `example` 围栏代码块中放一行示例 ID，可引用通过当前板型和固件检查的代码。正文引用的程序会随源文件更新，其余示例在手册中单独成页。通过 `get_concept`、`search_docs`、`get_example` 和 `get_dependencies` 检查实际返回。仅源码预览可能看不到依赖构建清单的示例。

## 新增开发板

板级 `knowledge/board.json` 的 `name` 用作中文显示名，`nameEn` 用作英文显示名。例如乐动掌控Max 的英文名为 Ledong Max。芯片型号 ESP32-S31 单独标注。固件、构建命令、目录和 MCP 精确查询继续使用板型 ID `LABPLUS_LEDONG_MAX_S31`。

1. 先完成实际固件移植，在 `boards/<ID>/port/mpconfigboard.cmake` 声明 MCU，并保持目录名、`ESP_VISION_BOARD_TYPE` 和固件上报值一致。
2. 参考现有板的 `knowledge/board.json`、`knowledge/hardware.json` 和可选的 `knowledge/modules.json`，删除不适用的能力、资料、说明和覆盖项。不要复制其他产品的照片和引脚映射。校验规范在 `knowledge/schema.json`。
3. 每块板只维护一套默认固件。沿用已有的 `profiles.standard.exclude` 记录该板明确关闭的能力。清单来自源码和显式声明，仍需核对真实构建产物和实物。
4. `modules` 列出需要额外导出的公共模块，`native` 将板级原生模块映射到 board.cmake 中的 C 源文件名（不含 .c）。公共 Python 模块由板级 `manifest.py` 中的 `freeze("$(ESP_VISION_ROOT)/modules/labplus", (...))` 文件清单选择，按需添加依赖的模块和 `require()` 库。公共视觉模块从现有构建配置取得。Python 接口优先读取 stub，否则从实现提取。如果同名模块的接口不同，在板级 `knowledge/stubs/<模块名>.pyi` 提供完整声明，优先级高于公共 stub。
5. 在 [gpio.json](../boards/LABPLUS_LEDONG_MAX_S31/knowledge/gpio.json) 登记原生 GPIO、保留用途、能力和物理接线。Wiki 与 MCP 共用此资料。插座标记仅用于接线和占用检查，固件直接使用 machine.Pin 编号。
6. 在公共规则中按模块或符号前缀声明能力要求，在板级 `overrides` 中声明参数范围和附加条件。为 `first` 选择一个本板默认固件能运行的实验。检查全部侧栏页面和目标板实际行为后再发布。

## 直接用 IO 的外接模块

1. 在 [io_profiles](io_profiles/) 选取单路 ADC、双路 ADC、数字输入、数字输出或数字与 PWM 输出。每个选项声明每路需要的模式、接口类别和固件入口。
2. 参考 [摇杆](modules/joystick/module.json) 或 [LED](modules/led/module.json) 登记信号名和使用说明。`provides` 与配置的 `options` 一一对应，能力 ID 先在 [能力表](capabilities/catalog.json) 登记。数字有效电平未核实时保留 null，输出禁止自动启动。
3. 板级 `knowledge/modules.json` 通过 `"genericIO": {"enabled": true, "exclude": []}` 选择加入，排除列表使用模块 ID。构建会检查当前配置的 API、接口和可用引脚数量。单路模式列出可选引脚，双路顺序按主控接口排列，均需核对模块线序。
4. [共享示例](../example/labplus/io/) 按 IO 类复用，模块页附带专属说明。需要读写寄存器、通信时序或特定标定算法时，按公共驱动指南单独实现。

## 能力自动推导

每款板只维护硬件事实和差异。固件构建仍由 CMake、板级配置和 manifest 控制。修改知识库不会开启硬件或增删固件模块。

1. 在公共词典中确定能力 ID。软件功能在 `capabilities/rules.json` 定义一次。`api` 要求有公开参考入口，`buildApi` 要求构建清单包含全部指定符号，`libraries` 要求所有库可解析，`requires` 声明前置能力，`interface` 对照板级 GPIO。条件定义和图像结果实例不能单独证明存在可调用的模块入口。
2. 以板级 `hardware.json` 为准登记器件。模拟输入按 `machine.ADC.read_u16` 检查，乐动掌控Max 通过板级 ADC 实现保留 0–2 V 校准。板级 `board.json` 的 `profiles.*.exclude` 排除后会继续关闭依赖这些能力的功能。
3. 传入 `--firmware-build` 后，匹配的板型和配置以该构建清单为依据。未提供对应构建时，参考资料中可识别的功能标作 `declared`，只有构建才可判断的功能标作 `unknown`。构建条件匹配为 `enabled`，条件缺失、板上未装配或配置关闭为 `disabled`，明确不支持为 `unsupported`，需配件为 `external`。查看 `basis`、`evidence` 和 `live` 分辨证据及限制。静态结果不证明设备可用、模型已部署或电气兼容。
4. 每个 `<BOARD>/standard/` 目录可独立部署，包含 `index.html`、`labplus.json`、`capabilities.json`、`external-modules.json` 和本板资源。匹配的构建还会生成 `python-api.json`、CSV 与待核对清单。输出根目录保留多板总览。总包和同版本独立包选其一加载到 MCP，避免重复注册同一板型配置。

## 本地构建

在仓库根目录使用 Python 3.11 及以上、Node.js 24。使用 Git 工作树以便记录源码提交。首次安装依赖建议使用虚拟环境。

```powershell
python -m pip install jsonschema
npm --prefix host/knowledge-mcp ci --ignore-scripts --no-audit --no-fund
$env:ESP_VISION_WORK_DIR = Join-Path $env:TEMP 'esp-vision'
$site = Join-Path $env:ESP_VISION_WORK_DIR 'labplus-wiki'
$version = Read-Host '请输入固件实际上报的完整版本'
python -X utf8 -B tools/ci/mcp/labplus/build.py --version $version --out $site
python -X utf8 -B tools/ci/mcp/labplus/test_build.py
node host/knowledge-mcp/scripts/check-labplus.mjs "$site/labplus.json"
```

生成成功后双击 `index.html`，断网检查导航、示例和本地 PDF。上线前使用全新的输出目录，避免保留旧资源。把整个目录部署到静态服务器或 GitHub Pages，保留相对路径。CI 工作流生成压缩制品，不自动发布网站。版本号由维护者指定；同一次构建包含的所有板型必须对应同一固件版本。开发验证请使用独立演示版本。

## 显示选型

带有 ``display-selection`` 指南的板型可通过 ``plan_display`` 获取选型建议。AI 根据目标效果推断 ``scene``，根据已有程序填写 ``active``，用 ``uses`` 列出同一时刻将使用的显示与触摸资源。例如摄像头加触摸控件用 ``camera_widgets``，已有普通显示时填 ``active="display"``，同时提交 ``uses=["display","lvgl"]`` 会报告直接显示冲突。只创建 ``image.Image`` 不占用面板。

查询结果提供建议路径、示例、切换或复用方式和冲突项。``live=false`` 表示只根据知识包和传入状态计算，不会打开串口或更改屏幕。已有句柄由原创建者释放。未确认占用者时先检查代码和当前固件是否有 ``display.owner()``，不要通过依次初始化两个驱动来判断。

## 更新 AI 编程指导

在 [programming-guide.json](programming-guide.json) 维护可变的编程建议。每条记录包含主题 `topic` 和 `zh_CN`、`en` 两种正文。同一主题可分多段，按文件顺序返回。保留不依赖硬件的 `general`。新主题直接加入数据，客户端通过 `availableTopics` 发现，不在 Skill 中写死主题列表。

| 字段 | 生效条件 |
| --- | --- |
| `requires` | 复用示例的板型、芯片、配置、能力、模块和符号匹配，`accessories` 另按本板外设目录筛选。支持的字段见 [schema.json](schema.json) 中的 `programmingGuide`。 |
| `example` | 只有该实验通过本板筛选才保留这段。以此字段引用实验，避免在无条件正文中硬编码实验编号。 |
| `concept` | 该主题必须有两种语言的 `get_concept` 内容。 |
| `buildOnly` | 为 `true` 时只在核对实际构建后保留。 |

每次编程任务先用 `list_boards` 选择精确版本、板型和配置，已知应用摘要时加入 `appSha256`。首次调用 `get_programming_guide` 省略 `topics`，读取通用段落和可选主题。后续调用带上第一次返回的 `snapshot.snapshotVersion`。例如以下参数中的版本和快照均须取自实际查询。

```json
{
  "board": "LABPLUS_LEDONG_MAX_S31",
  "profile": "standard",
  "firmwareVersion": "<exact firmwareVersion>",
  "snapshotVersion": "<snapshotVersion>",
  "lang": "zh_CN",
  "topics": ["display", "models"]
}
```

`sections` 中的 `concept` 和 `example` 可分别交给 `get_concept` 和 `get_example`。缺少的主题列在 `unavailableTopics`。旧知识包没有指导时返回 `available=false`。遇到 `BOARD_OR_VERSION_MISMATCH` 时重新核对原板和版本，禁止跨版本借用指导。知识库只提供参考，设备操作授权、数据保护和异常回退保留在 [开发技能](../host/labplus-plugin/skills/labplus-development/SKILL.md)。

首次迁移先更新服务、生成知识包，再更新一次本地开发技能并新建会话。以后只改编程建议时，用原固件版本和匹配的应用构建重新生成知识包，运行 `test_build.py` 和 `check-labplus.mjs`。后者同时检查 stdio 和本机临时端口上的 HTTP 服务。保留旧包，切换到已验证的新包后重启对应服务，检查新请求的 `snapshotVersion` 和修改的段落。要回退时换回旧包并重启。固件版本和应用摘要无需改变。本地 stdio 用户还需要同步新包，远程 HTTP 用户只需在新任务中重新查询。

### 在服务器运行 Labplus MCP

使用前文的 Node.js 环境和 `host/knowledge-mcp` 的锁定依赖，包含开发依赖。以下命令使用与本地相同的 `labplus.json`，可接多个文件路径。每个板型、版本和配置组合只能加载一次。

```powershell
$env:PORT = '8787'
node host/knowledge-mcp/scripts/labplus-http.mjs "$site/labplus.json"
```

服务只在 `127.0.0.1` 监听，默认端口 8787，使用无状态 Streamable HTTP 的 `POST /mcp`。仅面向不发送 `Origin` 的原生 MCP 客户端。上公网时由同机反向代理提供 HTTPS、访问控制和限流，转发到回环地址并使用回环 Host。不要移除客户端发来的 Origin。只加载允许分发的知识包，服务本身不做用户鉴权。静态 Wiki 站点不提供 MCP 接口。

在另一终端将服务作为 `labplus-knowledge` 注册。远程使用时换成自己的 HTTPS 地址。与下面的 stdio 方式二选一，不要重复注册同名服务。

```powershell
codex mcp add labplus-knowledge --url http://127.0.0.1:8787/mcp
```

## 接入 Codex

在仓库根目录继续执行下列命令。服务只读本地 JSON。选择稳定的输出目录，避免清理临时目录时删除配置指向的文件。

```powershell
$server = (Resolve-Path 'host/knowledge-mcp/scripts/labplus.mjs').Path
codex mcp add labplus-knowledge -- node $server "$site/labplus.json"
codex mcp list
```

将 `host/labplus-plugin/skills/labplus-development` 作为用户技能安装到 Codex 的 skills 目录，重新加载会话。更新知识包后重启对应 MCP 进程。服务可接受多个包路径，同一固件版本、板型和配置组合不能重复。版本不匹配时不要将开发包冒充已发布固件。

用 `list_boards` 获取选择条件，然后以精确的 `firmwareVersion`、`board` 查询 `get_api`、`get_example` 和 `get_peripherals`。可额外传入 `target` 和 `snapshotVersion` 做一致性校验。服务不会连接开发板或回退到官方最新版本。官方知识库继续使用独立的版本选择流程。

## 从固件构建生成 Python API 清单

在上面的 PowerShell 环境中，将 `$build` 指向已完成的应用构建目录，使用同一份源码和构建时的板型配置。构建目录需包含 `project_description.json`、`CMakeCache.txt`、应用二进制、`genhdr/moduledefs.h`、完整的 `genhdr/qstr.i.last` 和 `frozen_content.c`。另需保留构建时的 MicroPython 工作副本。增量构建若只留下部分预处理数据，请用独立目录完整构建一次。

```powershell
$build = Read-Host '应用构建目录'
$version = (Get-Content (Join-Path $build 'project_description.json') -Raw | ConvertFrom-Json).project_version
$site = Join-Path $env:ESP_VISION_WORK_DIR 'labplus-api'
python -X utf8 -B tools/ci/mcp/labplus/build.py --version $version --firmware-build $build --out $site
python -B tools/ci/mcp/labplus/test_build.py
node host/knowledge-mcp/scripts/check-labplus.mjs "$site/labplus.json"
```

生成器核对板型、目标芯片和版本，将清单附在指定配置下。请用本板默认构建对应的源码生成资料。用 `appSha256` 区分版本字符串相同的开发固件。没有传入构建目录时只生成原有参考资料。

- `python-api.json` 按模块记录原生注册项和冻结文件。同名模块合并来源，内置函数和容器类型查 `builtins`，保留内部模块供开发者排查。成员数量包含别名、属性和常量。无静态成员的模块也保留。
- `python-api.csv` 每行对应一个成员，无成员时保留模块行。`native` 来自预处理后的导出表，`instance` 对应图像结果对象，`source` 来自冻结文件对应的源码，`conditional` 表示条件定义或实例属性，`reexport` 表示转导出或代理。C 固定参数数量可能含实例，不能直接用作 Python 签名。部分签名来自类型声明。
- `api-review.csv` 列出参考资料中未匹配的条目，需核对动态属性、类型别名和编译选项。缺少静态证据不能单独证明接口不可用。
- `missingSources` 列出无法唯一定位的冻结源码。`unresolvedImports` 检查顶层直接导入及相应传递依赖，文件系统库、函数内导入、运行时别名与动态加载仍需实机验证。生成过程不会导入设备模块或操作硬件。

通过 MCP 的 `list_firmware_modules` 和 `get_firmware_api` 查询清单。原有 `get_api` 继续查询编程参考。教学示例通过 `rules.json` 单独维护，避免自动把内部函数当作教学入口。

## Wiki 主题分类

### 智能体和读者使用不同的入口

Labplus MCP 读取 `labplus.json`，沿用 ESP-VISION 原有服务，补充板型、固件成员、参数约束、使用条件和示例。与用户手册共用接口和硬件数据。长篇正文只嵌入静态网站，修改教学文字不会改变机器接口的清单。

手册从 `docs/zh_CN/api-reference/*.rst` 选取当前模块的说明、章节、代码和表格。完整的上游指南以原 Sphinx 文档为准。补充教学讲解时，在 [api-guides.json](api-guides.json) 按模块名添加 `text`、`heading` 或 `code` 段落。已存在的官方内容直接复用。板级图片、规格和接线仍在板级目录维护，器件用途和实验放在 [hardware-guide.json](../boards/LABPLUS_LEDONG_MAX_S31/knowledge/hardware-guide.json)，按能力 ID 关联器件，`example` 只引用已收录的实验。

在 [wiki-topics.json](wiki-topics.json) 中，`sources` 定义 API 来源、顺序和文档链接，`modules` 按完整模块名分组，每组的 `source` 指向一个来源。MicroPython 参考固定到 v1.28.0，ESP-VISION 在线文档中的 `{target}` 按芯片替换。升级固件基线时同步核对这些链接。Labplus 负责板级用法和驱动，第三方库按实际收录的模块展示，教学专用库单列。来源表示文档归属，不判定许可或设备可用性。

`#api` 合并编程说明和固件模块索引。有说明的模块可进入示例，其余可查看静态成员。源码模式保留 MicroPython 参考入口，不推断构建支持。固件内置示例和内部实现归入 `inventory`，包括前缀为 `_lp_` 的内部驱动。完整清单通过 `#inventory` 访问。MCP 的 `list_modules` 和 `list_firmware_modules` 返回已分类模块的 `apiSource`，`get_firmware_api` 另附主题和参考链接。

编程示例使用 `examples`，手写示例填示例 ID，通用 IO 示例用 `io:模块ID` 同时覆盖该模块的多个操作方式。

每个条目只设一个主分类，生成器检查重复项。页面仅显示当前板型和配置有内容的分类，未登记项进入“其他”。可通过 `#inventory/@python`、`#api/@education` 和 `#examples/@start` 直接打开分类。主题用于导航，不改变能力声明、固件导出或示例运行条件。

### 特定教学环境

`educore` 仅供指定教学平台和已有课程使用。通用任务优先选择 MicroPython、`mpython` 和模块自身的公开 API。教学环境与通用入口分开登记，外接模块用 `api` 指定通用入口，`teachingApi` 为教学适配器保留相同的硬件要求。已由主控 `manifest.py` 直接引入的库可在板级 `knowledge/stubs/` 下提供同名接口声明。固件清单仍按构建产物列出实际冻结的模块。

## 每块板的编程手册与官方 MCP

按板型维护一套默认固件。生成器先复用 `docs/board_model.py` 的芯片和板级判断，再按 `hardware.json` 和公共规则检查外设与依赖。`knowledge/rules.json` 的 `symbols` 按模块或成员前缀匹配，`capabilities` 要求全部具备，`anyCapabilities` 要求至少一项。`chapters` 约束整段通用教程，缺少摄像头时只跳过依赖采集的程序与章节，保留普通显示和离线图像处理讲解。

发布前用 `--firmware-build` 生成本板资料。构建中缺失的模块、未解析的导入依赖和未匹配的接口不会作为本板可用 API 推荐。静态导出与待核对项保留在清单中供开发者检查。没有构建产物时仅供源码预览，接线和运行状态需另行确认。更换开发板时使用新板的目录。

沿用上文的 `$site` 和 `$env:ESP_VISION_WORK_DIR`，在独立 Python 环境中运行以下命令。手册输出目录应为空。

```powershell
$folder = Join-Path $site 'LABPLUS_LEDONG_MAX_S31/standard'
python -m pip install -r tools/ci/mcp/labplus/requirements.txt
python -X utf8 -B tools/ci/mcp/labplus/manual.py --folder $folder --out (Join-Path $env:ESP_VISION_WORK_DIR 'manual')
```

打开手册目录下的 `index.html`。手册复用官方中文 API 章节、`.pyi` 参数说明、产品图片和实验。`labplus.json` 供 Labplus MCP 查询引脚、外接模块与接线条件。`mcp-pack.json` 由官方 `docs/gen_mcp.py` 数据按板型筛选，供已构建的官方 MCP 本地加载。同一 I/O 模板可以配套多个模块。两种 MCP 都按实验分别保留接线和依赖，官方索引使用示例压缩包里的唯一相对路径。Labplus 查询优先使用实验编号或 `downloadPath`，共享模板源路径不唯一时不返回猜测结果。

```powershell
node host/knowledge-mcp/dist/cli.js --pack (Join-Path $folder 'mcp-pack.json')
```

### 多板查询与资源

用 list_boards 选择板型和固件版本。设备接入时同时核对 target、appSha256，切换串口后再次核对身份。LABPLUS_Z20 的产品、引脚、硬件、外设、API 声明及中英文教学指南位于 [Z20 知识目录](../boards/LABPLUS_Z20/knowledge/)。实际能力和完整成员以对应构建的 python-api.json 为准。预览包不证明已编入 LVGL 或语音功能。

部署资源目录后，get_board 提供 assetTool 和 categories。调用 list_assets 时传入 board、firmwareVersion 与可选的 category 或 id。music 返回 MP3，speech/recognition 和 speech/synthesis 对应识别和合成，ai 按推理任务细分。按需下载 url，核对 bytes、sha256 及设备剩余空间，再用设备工具写入 target。上游链接校验失败时停止，避免写入不匹配的文件。OCR、NanoTrack 和人脸识别要同时准备同一组文件。API 匹配不能证明内存足够或存在摄像头。Z20 视觉推理应使用本地图片或数据。

## 摄像头型号与接入

内置摄像头（旧称板载摄像头）属于板级硬件。外接摄像头按产品系列、相机主控、产品版本建立唯一记录，和主控板的 MCU、固件版本分别维护。现有 AI 摄像头 4.0 使用 `labplus-ai/k230d/4.0` 查询，保留模块 ID `k230` 和 `k230.K230`。后续型号使用独立 ID，例如 `<系列>-<相机芯片>-v<版本>`，不复用旧 ID。协议兼容时可以共用驱动，不能据芯片相同推定协议兼容。

每款外接摄像头在 `knowledge/modules/<id>/module.json` 中写入 camera 的 family、processor、version、protocol 和 wiki，维护 aliases、keywords 与双语指南。按板在 modules.json 绑定实际驱动、端口路由与电气条件。没有匹配固件、接口或驱动时不推荐。以后出现同系列或同芯片多版本时，移除歧义简称的默认指向，要求先确定相机主控与产品版本。新示例用 accessories 声明外接模块条件，不要要求主控启用内置摄像头。

### 乐动模块目录

以[乐动模块商品目录](https://wiki.labplus.cn/src/products/ledong-module/index.html)中的可编程模块为范围。每个模块在 `modules/<id>/module.json` 的 `products` 登记商品名和相对页面路径。共用驱动的灯带用 `pixels` 区分灯数。裸负载、硬件连接件和独立主控不作为 GPIO 模块推荐。风速风向探头接 485 转换模块。

- 普通信号使用 `io_profiles` 和 `example/labplus/io`。数字循迹要两路数字输入，模拟循迹和摇杆要两路 ADC。PWM 调节占空比，不提供连续模拟电压。
- 协议模块在主控 manifest 启用对应驱动。板级 `modules.json` 使用 `ledongModules` 引入 `ledong-bindings.json` 的公共绑定，独立绑定可覆盖同名项。外接 RFID 需要硬件 I²C 和固件 RFID 组件。公开示例位于 `example/labplus/ledong_modules`。
- 先按商品名查询 `get_external_module`，再按实物丝印、供电、方向和引脚能力确定接线。拨码地址使用七位整数传给 `find_available_ports` 和 `check_module_compatibility`。数码管确认芯片，TM1650 同时占用 0x24 及 0x34–0x37。气压使用外接 SPL06 的 0x77 地址。公共总线由主控管理。
- 例程定义函数，导入时不运行。例子中 `gpio` 为本板原生编号，`bus` 为已确认的 I²C 对象。语音识别及合成使用 115200，实物为 9600 时传入对应的 baud 参数。中文合成示例用 GB2312 字节。电导率仅返回两个原始字节。

## 板级检索和审核

`search_knowledge` 接受与其他 Labplus 工具相同的板型和精确版本选择，支持 `query`、可选的 `kind`（example、api、guide、capability）以及 1 至 30 的 `limit`。例如在已选 Z20 的查询参数中加入 `{"query":"我想做个听歌的播放器","kind":"example"}`。工具对该快照已公开的内容建立内存索引，结合中英文同义词、中文相邻字、词频和标题相关度排序。无需外部模型服务。命中结果提供编号、匹配词和摘要，生成程序前再用 get_example、get_dependencies 或 get_api 验证。search_docs 保留原有的精确文本查找。

将 SITE 设为生成目录，WORK 设为仓库外工作目录。检查所有可见示例和编程指导，生成只供维护者使用的离线管理页。

```bash
python -B tools/ci/mcp/labplus/quality.py "$SITE/labplus.json" --out "$WORK/quality.json"
python -B tools/ci/mcp/labplus/review.py "$SITE/labplus.json" --out "$WORK/review.html"
python -B tools/ci/mcp/labplus/test_delivery.py
```

检查器静态分析直接导入和别名调用，核对可见接口、板型条件、依赖、示例引用和双语指南。编译清单已排除的参考项和未解析的导入以提示显示。错误阻止打包。运行时创建的实例、动态属性、文件内容与硬件接线仍需另外验证。用 `--baseline` 指定旧快照或旧发布目录查看差异。预览页可以导出下一次的板型选择，完整包才可导出发布审核单。详见[打包和双环境发布](../tools/labplus/release/README.md#从-gitlab-构建到审核发布)。

### Search and audit

Use `search_knowledge` with the selected board, profile and exact firmware version. Set query to a Chinese or English task description and optionally restrict kind to example, api, guide or capability. The local index ranks public records with bilingual concepts, Chinese bigrams and weighted terms. Verify the returned IDs with exact lookup tools. The commands above check direct imported calls, board requirements, lesson references and bilingual guidance without running examples. Inventory warnings require review. Dynamic calls and physical hardware require separate verification. Compare versions with `--baseline`. A preview can export board selections. Only a complete archive supports a release receipt.
