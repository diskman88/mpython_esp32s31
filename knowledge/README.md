# Labplus 产品资料维护指南

网站和智能体使用同一份生成数据。产品维护人员更新源资料，开发人员维护接口声明和示例规则。生成目录放在仓库外，不提交 HTML、知识包、构建缓存或本地配置。

## 在新电脑继续维护

使用 Git 检出包含 Labplus 修改的分支。下文以 Windows PowerShell、Python 3.11 和 Node.js 24 为例。在已有仓库中先检查 `git status`，保留本地修改。以下初始化命令均从仓库根目录运行。只做文档预览无需连接开发板或安装 ESP-IDF。

```powershell
git submodule update --init lib/micropython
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
| 外接模块 | [modules/](modules/) 下每个型号的 `module.json` | `provides` 定义可实现的功能。`interface` 指定总线或信号类型。`signals` 是所需的独立信号数，I²C 使用共享双线总线。`address` 是十进制默认地址。 |
| 模块与主控关系 | [modules.json](../boards/LABPLUS_LEDONG_MAX_S31/knowledge/modules.json) | 逐板指定 `genericIO`、`occupiedAddresses`、驱动、调用入口和电气核实状态。只有已登记且通过配置、接口和 API 筛选的组合进入外接列表。 |
| 代码与复用边界 | [公共驱动指南](../drivers/labplus/README.md) | 区分公共协议、上游库、板级适配和板载专用驱动。 |

例如距离测量有 [I²C 超声波](modules/bluebit-ultrasonic/module.json) 和 [HC-SR04](modules/hcsr04/module.json) 两个实现。先按功能找候选，再根据具体型号选择驱动。兼容性与默认板型无关。多个插座共享 I²C0 时，同一地址仍会冲突。已知占用可传给 MCP 的 `find_available_ports` 和 `check_resource_conflicts`。检查按整只插座预留，不读取实时设备，不探测接线、波特率、电源负载或电平。启用电气核实前请确认具体模块版本和所有列出的候选口。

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

以 [Ledong MAX 板级清单](../boards/LABPLUS_LEDONG_MAX_S31/knowledge/board.json) 为例，产品外观图放入 `photos` 数组，接口标注图在 `resources` 中登记为 `pinout`。本地接口图片会在产品概述、引脚与接口定义和产品资料页展示，无需再次放入 `photos`。在板级 `knowledge/gpio.json` 的 `connectors` 登记扩展口位置和线序，在 `product.interfaces` 补充其余接口，便于 MCP 的 `get_wiring` 查询。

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

## 新增开发板

1. 先完成实际固件移植，在 `boards/<ID>/port/mpconfigboard.cmake` 声明 MCU，并保持目录名、`ESP_VISION_BOARD_TYPE` 和固件上报值一致。
2. 参考现有板的 `knowledge/board.json`、`knowledge/hardware.json` 和可选的 `knowledge/modules.json`，删除不适用的能力、资料、说明和覆盖项。不要复制其他产品的照片和引脚映射。校验规范在 `knowledge/schema.json`。
3. 每块板只维护一套默认固件。沿用已有的 `profiles.standard.exclude` 记录该板明确关闭的能力。清单来自源码和显式声明，仍需核对真实构建产物和实物。
4. `modules` 列出需要额外导出的公共模块，`native` 将板级原生模块映射到 board.cmake 中的 C 源文件名（不含 .c）。`extensions` 为 true 时扫描已冻结的 extensions 目录。公共视觉模块从现有构建配置取得。Python 接口优先读取 stub，否则从实现提取。如果同名模块的接口不同，在板级 `knowledge/stubs/<模块名>.pyi` 提供完整声明，优先级高于公共 stub。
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
2. 以板级 `hardware.json` 为准登记器件。例外只写差异，例如 S31 的模拟输入经 `mpython.MPythonPin.read_analog` 和 `_ledong_adc.read_mv` 实现，在 `overrides.pin.analog` 覆盖通用 ADC 检查。板级 `board.json` 的 `profiles.*.exclude` 排除后会继续关闭依赖这些能力的功能。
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

按板型维护一套默认固件。生成器先复用 `docs/board_model.py` 的芯片和板级判断，再按 `hardware.json` 和公共规则检查外设与依赖。`knowledge/rules.json` 的 `symbols` 按模块或成员前缀匹配，`capabilities` 要求全部具备，`anyCapabilities` 要求至少一项。`chapters` 约束整段通用教程，例如缺少摄像头时隐藏依赖拍摄的教程，仍可查阅离线图像处理接口。

发布前用 `--firmware-build` 生成本板资料。构建中缺失的模块、未解析的导入依赖和未匹配的接口不会作为本板可用 API 推荐。静态导出与待核对项保留在清单中供开发者检查。没有构建产物时仅供源码预览，接线和运行状态需另行确认。更换开发板时使用新板的目录。

沿用上文的 `$site` 和 `$env:ESP_VISION_WORK_DIR`，在独立 Python 环境中运行以下命令。手册输出目录应为空。

```powershell
$folder = Join-Path $site 'LABPLUS_LEDONG_MAX_S31/standard'
python -m pip install -r tools/ci/mcp/labplus/requirements.txt
python -X utf8 -B tools/ci/mcp/labplus/manual.py --folder $folder --out (Join-Path $env:ESP_VISION_WORK_DIR 'manual')
```

打开手册目录下的 `index.html`。手册复用官方中文 API 章节、`.pyi` 参数说明、产品图片和实验。`labplus.json` 供 Labplus MCP 查询引脚、外接模块与接线条件。`mcp-pack.json` 由官方 `docs/gen_mcp.py` 数据按板型筛选，供已构建的官方 MCP 本地加载。多个模块共用一份示例文件时，官方搜索索引按路径合并，Labplus 仍逐项保留。

```powershell
node host/knowledge-mcp/dist/cli.js --pack (Join-Path $folder 'mcp-pack.json')
```
