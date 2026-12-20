---
name: labplus-knowledge-maintainer
description: 在 ESP-VISION 仓库中维护 Labplus 板型、能力规则、驱动与 MicroPython API 声明，生成和验证板级 MCP 知识包、教学示例及 Sphinx 产品 Wiki。适用于换机继续维护、新增开发板或外接模块、排查板型差异和文档与固件不一致。仅使用开发板编程时优先查阅 labplus-development。
---

# Labplus 知识库维护

从 Git 仓库根目录读取 `AGENTS.md` 和 `knowledge/README.md`。安装在用户目录的 Skill 与源码可能不同步，使用当前检出版本的命令、规则和测试。找不到这些文件时先核对仓库和分支。换机安装与验证见 `knowledge/README.md` 开头。

跨电脑接续时先检查当前分支、跟踪分支、工作区和最近提交。按维护指南“多台电脑交替工作”判断是否需要同步。保留未提交工作，不自动强推。完成后说明已验证内容、未同步文件与远端提交状态。

## 判断修改入口

- 编程选型、引脚、模型、排错等可变指导统一维护在 `knowledge/programming-guide.json`。按能力、符号和示例约束中英文段落，通过 `get_programming_guide` 核验实编译与裁剪结果。保持用户端 Skill 的查询流程和设备授权边界稳定。更新知识包要核对快照变化、重启服务并验证两种传输，详见 `knowledge/README.md`。

- 先确认 `boards/<BOARD>/` 和目标芯片。每板一套默认固件，保留现有 `standard` 路径。乐动掌控Max 的 ID 为 `LABPLUS_LEDONG_MAX_S31`。复用 `docs/targets.py` 和 `docs/board_model.py`，不要复制官方的宏解析逻辑。
- 维护实际 API 时从固件实现、manifest 和 `.pyi` 核对名称、签名、单位、范围、返回值、异常和释放操作。检查 `docs/gen_mcp.py` 的注释解析。静态清单允许包含内部成员和待核对项，面向编程的 API 只推荐匹配当前板的公开接口。
- 公共能力定义与识别条件放在 `knowledge/capabilities/`。板载器件、缺失项、私有能力和例外放在板级 `knowledge/hardware.json`。在 `knowledge/rules.json` 约束模块、成员前缀、示例和教程。缺一个器件时保留仍可独立使用的成员，例如无摄像头仍能处理离线图像。
- 丝印 P 标签从目标板 `mpython.py` 的 `PIN_MAP` 读取。数字、IO 和 GPIO 前缀使用原生编号。切换板型重新解析。用同一标签映射不同 GPIO 的测试覆盖板型隔离，校验保留脚及别名冲突。
- 外接模块查 `knowledge/modules/` 和板级 `knowledge/modules.json`。普通数字、模拟、PWM 信号先复用 `knowledge/io_profiles/`。需要协议的通用驱动按模块放在 `modules/labplus/`，主控特有适配放在板级目录。查清实际 GPIO、线序、电气条件、总线和地址占用，避免把可连接写成已连接。
- 面向读者的产品信息和图片从板级 `knowledge/board.json` 及其资源目录维护，实验说明查 `hardware-guide.json`。官方章节沿用 `docs/zh_CN/api-reference/`，补充说明查 `knowledge/api-guides.json`，分类查 `knowledge/wiki-topics.json`。通用教学优先 `machine` 和 `mpython`，单列 `educore`。
- 通过 `knowledge/api-guides.json` 的 `section` 和 `example` 引用已核实的章节与程序，依赖特定实验的说明用 `requiresExamples` 约束。核对 `examples.zip`、Wiki、手册、两种 MCP 的下载路径和依赖。用旧固件或缺少相应硬件的配置验证隐藏效果。
- 交互式 Wiki 使用 `tools/ci/mcp/labplus/wiki.html`。Sphinx 中文手册使用同目录 `manual.py` 和 `theme/`。保留分级导航、产品横幅、实拍图、参数表及连续 API 参考。修改源文件后重新生成，不直接编辑导出页面。

## 验证

1. 按维护指南在仓库外构建。仅源码时标记为预览。用实际构建核验时匹配板型、版本和应用摘要，不把上次的构建结果用于另一板。
2. 运行 `test_build.py` 和 `check-labplus.mjs`。对新增差异同时验证可用与不可用两种情况，检查关联示例、外接模块和保留接口。检查同 MCU 的另一板不会继承私有能力。
3. 区分专用服务读取的 `labplus.json` 和官方单包加载器读取的 `mcp-pack.json`。检查 Agent 查询返回的板型、能力、签名和依赖。静态结果无法证明设备已接入或可正常运行。
4. 检查 Sphinx 构建、链接、图片、桌面和手机导航。说明实际验证范围。生成站点、安装 Skill、连接 MCP、烧录设备和发布网站是独立操作，按当前请求执行。
