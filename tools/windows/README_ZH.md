# 乐动掌控Max · Windows 固件开发

[English](README.md) · 适用板型 `LABPLUS_LEDONG_MAX_S31`。在固件仓库根目录打开 Windows x64 PowerShell 7。编译无需连接开发板，也无需安装 WSL、Skill 或 MCP。

## 已装好环境

新开终端后，依次运行以下两条命令。第一行开头的点和空格会让脚本在当前终端加载环境。看到 `Ready` 后再运行第二行。

```powershell
. .\tools\windows\Enter-Labplus.ps1
idf.py --board $LabplusBoard -B $LabplusBuild build
```

脚本从自身位置定位仓库。默认使用 `IDF_PATH`，未设置时查找仓库旁的 `esp-idf-v6.1.1`。输出放在 `ESP_VISION_WORK_DIR` 下，未指定时使用系统临时目录下的 `esp-vision`。如需保留构建缓存，可把下列路径换成本机目录。不要将个人配置提交到仓库。

```powershell
. .\tools\windows\Enter-Labplus.ps1 -Idf 'C:\esp\v6.1.1\esp-idf' -Work 'D:\esp-work'
```

## 新电脑首次安装

1. 安装 PowerShell 7、Git for Windows 和 64 位 Python 3.13，确保 `git --version` 和 `python --version` 正常。Git 安装目录应包含 `usr\bin\patch.exe`。
2. 在 [Visual Studio Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/) 中选择“使用 C++ 的桌面开发”。确认安装 MSVC v143（VS 2022，x64/x86，14.44）和 Windows SDK。它们负责生成 Windows 主机工具 `mpy-cross.exe`。ESP32-S31 交叉编译器、CMake、Ninja、ccache 和 Python 虚拟环境由 ESP-IDF 安装。
3. 将固件仓库检出到本地短路径，尽量避免空格。首次构建需要联网下载依赖。在仓库根目录检查是否有未保存的子模块改动，确认后同步到项目锁定版本。

```powershell
git status --short --branch
git submodule update --init --recursive
if ($LASTEXITCODE) { throw '子模块同步失败' }
git -C lib/lv_binding_micropython submodule status pycparser
```

4. 本脚本使用 S31 的 ESP-IDF v6.1.1 专用副本。下列命令会将它放在固件仓库旁。已有 v6.1.1 时将 `$IdfDir` 改为现有绝对路径，跳过克隆。已安装工具链时也可跳过 `install.ps1`。

```powershell
$IdfDir = Join-Path (Split-Path $PWD.Path) 'esp-idf-v6.1.1'
git clone --recursive --branch v6.1.1 https://github.com/espressif/esp-idf.git $IdfDir
if ($LASTEXITCODE) { throw 'ESP-IDF 克隆失败' }
pwsh -NoProfile -File "$IdfDir\install.ps1" esp32s31
if ($LASTEXITCODE) { throw 'ESP-IDF 安装失败' }
```

5. 本板 480×854 RGB 屏需要依次应用 [PARLIO VSYNC 补丁](../patches/esp-idf-v6.1-s31-parlio-rgb-vsync-driver.patch)和 [RGB DMA 停机补丁](../patches/esp-idf-v6.1-s31-rgb-dma-stop.patch)。先核对 IDF 路径及改动，确认允许修改这个专用副本后，在同一窗口执行以下命令。

```powershell
git -C $IdfDir status --short
. .\tools\windows\Enter-Labplus.ps1 -Idf $IdfDir -ApplyDisplayPatch
git -C $IdfDir diff --stat
```

只有显式指定 `-ApplyDisplayPatch` 才会修改 IDF 源码。首次安装请使用干净的 IDF 副本。已应用 VSYNC 补丁的电脑，先检查 `git -C $IdfDir diff`，再执行同一命令即可补上 DMA 停机补丁。升级后重新编译应用。脚本会跳过已安装的补丁。预期仅修改 `esp_lcd_panel_rgb.c` 和 `esp_lcd_panel_rgb.h`，出现 `v6.1.1-dirty` 属正常现象。正常激活会检查子模块和工具版本，启用 UTF-8 与 ccache，调用 `export.ps1`。脚本不会自动烧录或修改系统环境变量。

## 编译与验证

```powershell
idf.py --board $LabplusBoard -B $LabplusBuild build
if ($LASTEXITCODE) { throw '请检查第一处构建错误' }
Get-Item "$LabplusBuild\esp-vision.bin", "$LabplusBuild\partition_table\partition-table.bin"
Get-Content "$LabplusBuild\app-flash_args"
```

只改应用时可用 `idf.py --board $LabplusBoard -B $LabplusBuild app`。复用同一构建目录，用 `ccache -s` 查看缓存。即使 `-B` 不同，同一仓库也会共用 `build/micropython/idf6.1`。请等一次 IDF 操作结束再开始下一次，避免重建时移除另一个任务正在使用的文件。不要手改生成目录。

## 可选的烧录和调试

用设备管理器或下方命令确认接口。通过插拔数据线区分 USB-Serial-JTAG 烧录口和 USB-OTG CDC 调试口。先关闭占用相应端口的程序。

```powershell
Get-PnpDevice -PresentOnly -Class Ports | Select-Object FriendlyName,InstanceId
$Port = Read-Host '输入 USB-Serial-JTAG 串口号，例如 COM 加数字'
```

核对[本板分区表](../../boards/LABPLUS_LEDONG_MAX_S31/port/partitions-16MiB-esp-vision.csv)。旧布局即使应用起点同为 `0x10000`，容量也可能更小。分区不明或有旧数据时先停止写入，核实迁移与备份方案。

- 已确认分区表相同且从 factory 启动的板子使用 `idf.py --board $LabplusBoard -B $LabplusBuild -p $Port app-flash`。
- 已确认可初始化的空板使用 `idf.py --board $LabplusBoard -B $LabplusBuild -p $Port flash`，同时写入引导程序和分区表。不要在应用烧录报错后自动改用此命令。

写入校验和复位后，调试可使用 Node.js 22+ 及 [Device CLI](../../host/device-cli/README.md)。安装了 ESP-VISION 插件时也可使用其中的 `cli\device-cli.mjs`。等待 OTG 串口重新出现，输入完整路径和调试串口号。

```powershell
$Cli = Read-Host '输入 device-cli.mjs 完整路径'
$DebugPort = Read-Host '输入 USB-OTG 串口号'
node $Cli inspect --port $DebugPort --fields identity,storage,runtime --json
```

核对板名、固件版本、运行状态及 Flash 挂载情况。空闲时预期 `runtime.state` 为 `ready`。存储异常时保留错误信息，避免直接格式化。

## 只有 USB-OTG 时更新应用

[固件开发指南](../labplus/README_ZH.md) · [模型与推理](../labplus/ML_ZH.md)

已运行 ESP-VISION EV-MUX v4 且能切换下载模式的乐动掌控Max，可用同一条 OTG 数据线更新和调试。此工具只支持已核对的 S31 rev 0、IDF 6.1.1、16 MiB factory 布局。使用自己构建的可信产物，确认从 factory 启动。先停止用户脚本并释放串口。调试口切换为 ROM 口时 COM 编号可能改变，无需猜测新端口。

在已激活 IDF 的 PowerShell 使用 Node.js 22+ 和 IDF 的 Python（含 pyserial）。首次准备本仓库的 Device Core 依赖。默认检查会连接指定的运行时，不会复位或写入。

```powershell
npm --prefix host/device-core install --ignore-scripts --no-audit --no-fund --package-lock=false
if ($LASTEXITCODE) { throw '安装 Device Core 依赖失败' }
$Otg = Read-Host '当前 USB-OTG 运行时 COM 口'
node tools/windows/flash-otg.mjs $Otg $LabplusBuild
```

核对上述输出后，按需执行写入。此步会重启开发板。

```powershell
node tools/windows/flash-otg.mjs $Otg $LabplusBuild --write
```

脚本通过 pyserial 获取 USB 序列号和位置，交由 Device Core 跟踪 ROM 端口。写入前复核 MAC、芯片版本、安全状态和完整分区表，仅更新应用并校验。默认检查不验证板上分区。若无法识别、端口被占用或布局不符，先停止，核对板型和连线。切入 ROM 后如有失败，确认是否已写入，必要时手动复位。成功后重新枚举并用上文的 inspect 检查。不要自动改用全量烧录。

## 常见报错

| 现象 | 处理 |
| --- | --- |
| `undefined reference to ledong_adc_module` | 旧版 ADC 迁移后，MicroPython 增量构建可能残留已移除模块的注册记录。为 `$LabplusBuild` 指定新的空目录，再执行 `idf.py --board $LabplusBoard -B $LabplusBuild app`。如确认原目录只有可重建的构建产物，也可对原目录执行一次 `idf.py --board $LabplusBoard -B $LabplusBuild fullclean` 再编译 |
| `CreateProcess failed` / `command line too long` | 蓝牙开启后，最终编译命令可能超出 Windows 长度限制。确认使用新版 `board.cmake`、Ninja 和正确板型，重新配置后检查最终 ELF 的编译命令是否通过 `@` 文件传参。 |
| `ninja failed with exit code 1` | 在提示的 `idf_py_stdout_output_*` 中查找第一个 `FAILED:` 和后面的错误。CMake Deprecation Warning 通常可以先跳过 |
| `mpy-cross.exe` 报 C2220、C4047 或 C4815 | 检查日志的 `cl.exe` 路径。MSVC 14.52 可能将警告视为错误。无显式工具集时，项目会在默认 14.5x 的同一 VS 实例中优先选用已安装的 14.44。缺少时补装 v143 14.44，重开普通 PowerShell 7，加载脚本后重试 |
| `UnicodeEncodeError: 'gbk'` | 激活脚本会在加载 IDF 前设置 `PYTHONUTF8=1` 和 `PYTHONIOENCODING=utf-8`，可覆盖 CMake 捕获的 Python 输出 |
| 找不到 `patch.exe` 或 `pycparser` | 检查 Git for Windows 的 `usr\bin`，或重新同步 LVGL 的嵌套子模块。TinyUSB 的 GNU patch 与 IDF 显示补丁是两个独立步骤 |
| 屏幕初始化失败或 VSYNC 字段缺失 | 核实 `$env:IDF_PATH` 和补丁应用目录相同。检查第 5 步的两个文件 |
| 找不到 `--board` 或生成文件消失 | 回到包含 `idf_ext.py` 的根目录，检查有无其他终端或 IDE 正在运行 IDF 任务，待其退出再重试 |
