Labplus 产品 Wiki
========================

:link_to_translation:`en:[English]`

在仓库根目录使用 Python 3.11 或更高版本，安装 ``jsonschema`` 后运行以下命令。发布时将 ``dev`` 替换为固件上报的完整版本。

.. code-block:: sh

    python tools/ci/mcp/labplus/build.py --version dev --out ../labplus-wiki

打开输出目录中的 ``index.html``，选择板型和配置，查询接口、实验与产品资料。只读 MCP 服务使用同目录下的 ``labplus.json``。静态部署时请复制整个输出目录。

在 ``boards/<ID>/knowledge/board.json`` 登记照片、手册和规格书。在 ``knowledge/rules.json`` 声明示例所需的板型、芯片、能力和接口。目录约定和接入命令见仓库的 ``knowledge/README.md``。

“产品介绍”下设产品概述、规格参数、引脚与接口、机械信息。引脚功能图按固件映射生成，实际位置请查阅对应版本的标注图。“产品资料”集中提供图纸、模型、手册和规格书。

公共词典和识别规则位于 ``knowledge/capabilities/``。每块板在 ``knowledge/hardware.json`` 登记器件与差异，``knowledge/gpio.json`` 记录接口，``knowledge/modules.json`` 绑定外接产品。生成器检查引脚、导出符号、库和前置能力。源码声明与构建匹配分别标注，运行状态和电气兼容性仍需实物核实。每个板型和配置目录包含独立 Wiki、``capabilities.json`` 和 ``external-modules.json``。

面向编程助手的指导
--------------------

在 ``knowledge/programming-guide.json`` 中维护中英文编程建议。生成器按板型、构建能力和可用示例筛选内容，写入 ``labplus.json``。在 ``labplus-knowledge`` 中以精确板型、配置和固件版本调用 ``get_programming_guide``，默认返回通用指导和 ``availableTopics``。通过 ``topics`` 选择主题，例如 ``["pins", "i2c"]``。后续查询沿用同一 ``snapshotVersion``。

本地标准输入输出和服务器端 Streamable HTTP 共用同一知识包。更新建议后重新生成、验证并重启知识服务即可。首次接入需要支持该工具的服务和开发技能。设备操作授权始终保留在本地。

固件 Python API 清单
--------------------

传入 ``--firmware-build`` 指定已完成的应用构建目录，使用 ``--profile standard`` 选择配置。使用与构建匹配的源码及完整版本号。生成器核对板型、芯片与版本并记录应用 SHA-256。配置需另行确认。所需构建文件见 ``knowledge/README.md``。

打开固件 Python API 页面或查阅 ``python-api.json``、``python-api.csv``。静态清单包括原生导出、冻结源码成员、条件属性和内部模块。导入依赖及动态成员需在设备上核对。``api-review.csv`` 收录参考资料中未匹配到静态成员的条目。通过 ``list_firmware_modules`` 和 ``get_firmware_api`` 查询清单。

固件清单与 API 参考按功能分类，编程示例按实验任务分类，使用教程按语言分组。点击主题可筛选当前页面，选择“全部”可恢复完整列表。搜索支持主题名称和完整 API 名。

左侧目录分为产品介绍、硬件与扩展、学习指南、编程示例、API 参考和固件 Python API。点击一级标题展开子菜单。手机上点击“目录”切换页面。仅附带构建清单时显示固件 Python API。
