# Ledong Max firmware on Windows

[中文](README_ZH.md) · Use Windows x64 PowerShell 7 at the firmware repository root. The target is `LABPLUS_LEDONG_MAX_S31`. Compilation works without hardware, WSL, agent skills or MCP.

## Start a session

Dot-source the script with the leading dot and space. Wait for `Ready` before running the build.

```powershell
. .\tools\windows\Enter-Labplus.ps1
idf.py --board $LabplusBoard -B $LabplusBuild build
```

The script locates the repository from its own path. It uses `IDF_PATH` or a sibling checkout named `esp-idf-v6.1.1`. Build output goes under `ESP_VISION_WORK_DIR` or `esp-vision` in the system temporary directory. For persistent caching, supply a separate workspace. Adjust these example paths locally.

```powershell
. .\tools\windows\Enter-Labplus.ps1 -Idf 'C:\esp\v6.1.1\esp-idf' -Work 'D:\esp-work'
```

## First installation

1. Install PowerShell 7, Git for Windows including `usr\bin\patch.exe` and 64-bit Python 3.13. Check `git --version` and `python --version`.
2. In [Visual Studio Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/), select Desktop development with C++, MSVC v143 (VS 2022 x64/x86, 14.44) and a Windows SDK. These build the Windows host tool `mpy-cross.exe`. ESP-IDF installs the RISC-V compiler, CMake, Ninja, ccache and a Python environment.
3. Use a short local checkout path without spaces. Initial setup and builds need network access. Review local submodule changes before synchronizing the pinned revisions.

```powershell
git status --short --branch
git submodule update --init --recursive
if ($LASTEXITCODE) { throw 'Submodule update failed' }
git -C lib/lv_binding_micropython submodule status pycparser
```

4. Use a dedicated ESP-IDF v6.1.1 checkout for this script. To reuse one, set `$IdfDir` to its absolute path and skip the clone. Skip `install.ps1` if the toolchain is already installed.

```powershell
$IdfDir = Join-Path (Split-Path $PWD.Path) 'esp-idf-v6.1.1'
git clone --recursive --branch v6.1.1 https://github.com/espressif/esp-idf.git $IdfDir
if ($LASTEXITCODE) { throw 'ESP-IDF clone failed' }
pwsh -NoProfile -File "$IdfDir\install.ps1" esp32s31
if ($LASTEXITCODE) { throw 'ESP-IDF installation failed' }
```

5. The 480×854 RGB panel needs the [PARLIO VSYNC patch](../patches/esp-idf-v6.1-s31-parlio-rgb-vsync-driver.patch) followed by the [RGB DMA shutdown patch](../patches/esp-idf-v6.1-s31-rgb-dma-stop.patch). Review the IDF path and local changes before opting in to modify this checkout.

```powershell
git -C $IdfDir status --short
. .\tools\windows\Enter-Labplus.ps1 -Idf $IdfDir -ApplyDisplayPatch
git -C $IdfDir diff --stat
```

Only `-ApplyDisplayPatch` changes IDF sources. Start with a clean checkout for a new installation. If the VSYNC patch is already present, review `git -C $IdfDir diff` and run the same command to add just the DMA patch. Rebuild the application after upgrading. The script skips installed patches. Expect changes to `esp_lcd_panel_rgb.c` and `esp_lcd_panel_rgb.h` and a possible `v6.1.1-dirty` version. Normal activation checks submodules and tools, enables UTF-8 and ccache, and runs `export.ps1`. It leaves system settings and attached boards alone.

## Verify the build

```powershell
idf.py --board $LabplusBoard -B $LabplusBuild build
if ($LASTEXITCODE) { throw 'Check the first build error' }
Get-Item "$LabplusBuild\esp-vision.bin", "$LabplusBuild\partition_table\partition-table.bin"
Get-Content "$LabplusBuild\app-flash_args"
```

For application changes use `idf.py --board $LabplusBoard -B $LabplusBuild app`. Reuse the build directory and check cache statistics with `ccache -s`. IDF commands in one checkout share the generated `build/micropython/idf6.1` tree even with different `-B` paths. Run one at a time and leave generated files untouched.

## Optional flashing and debugging

Use Device Manager or the following command to identify USB-Serial-JTAG for flashing and USB-OTG CDC for debugging. Reconnect one cable at a time if necessary. Close programs holding the selected port.

```powershell
Get-PnpDevice -PresentOnly -Class Ports | Select-Object FriendlyName,InstanceId
$Port = Read-Host 'USB-Serial-JTAG COM port'
```

Check the installed layout against the [board partition table](../../boards/LABPLUS_LEDONG_MAX_S31/port/partitions-16MiB-esp-vision.csv). Older layouts can have smaller application partitions at the same `0x10000` offset. Resolve unknown layouts and backup requirements before writing.

- For a matching layout booting factory, run `idf.py --board $LabplusBoard -B $LabplusBuild -p $Port app-flash`.
- For a blank board approved for initialization, use `idf.py --board $LabplusBoard -B $LabplusBuild -p $Port flash` to include the bootloader and partition table. Never use this as an automatic fallback after a failed application flash.

After write verification and reset, use Node.js 22+ and [Device CLI](../../host/device-cli/README.md) for an optional runtime check. The ESP-VISION plugin also ships `cli\device-cli.mjs`. Wait for the OTG port to reappear.

```powershell
$Cli = Read-Host 'Full path to device-cli.mjs'
$DebugPort = Read-Host 'USB-OTG COM port'
node $Cli inspect --port $DebugPort --fields identity,storage,runtime --json
```

Check board identity, firmware version, runtime state and Flash mount status. Expect `runtime.state` to be `ready` when idle. Preserve storage errors for diagnosis and avoid formatting.

## Application update over USB-OTG alone

[Firmware guide](../labplus/README.md) · [Models and inference](../labplus/ML.md)

A Ledong Max running ESP-VISION EV-MUX v4 with download handoff can update and debug on one OTG cable. This tool covers the qualified S31 rev 0, IDF 6.1.1, 16 MiB factory layout only. Use trusted local build output and confirm factory boot. Stop the user script and release the port. Windows may assign a different ROM port during handoff.

Use Node.js 22+ and the activated IDF Python with pyserial. Install the local Device Core dependencies once. Preflight connects to the selected runtime without resetting or writing.

```powershell
npm --prefix host/device-core install --ignore-scripts --no-audit --no-fund --package-lock=false
if ($LASTEXITCODE) { throw 'Device Core dependency installation failed' }
$Otg = Read-Host 'Current USB-OTG runtime COM port'
node tools/windows/flash-otg.mjs $Otg $LabplusBuild
```

After checking the output, run the following command to update and reboot.

```powershell
node tools/windows/flash-otg.mjs $Otg $LabplusBuild --write
```

The helper uses pyserial for USB serial and location so Device Core can track the ROM port. Only the write command checks the installed partition table, chip revision, security state and ROM MAC before updating and verifying the application. Stop on ambiguity, busy ports or layout differences. If a failure occurs in ROM mode, determine whether writing started and manually reset if needed. Enumerate again and inspect the runtime after reboot. Avoid automatic full-flash fallback.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| `undefined reference to ledong_adc_module` | After migrating to machine.ADC, an incremental build can retain obsolete MicroPython registrations. Set `$LabplusBuild` to a fresh directory and run `idf.py --board $LabplusBoard -B $LabplusBuild app`. If the old directory contains only disposable build output, you can instead run `idf.py --board $LabplusBoard -B $LabplusBuild fullclean` once before rebuilding there |
| `CreateProcess failed` / `command line too long` | The final compiler command can exceed the Windows length limit with Bluetooth enabled. Check the board selection, Ninja and updated `board.cmake`. Reconfigure and confirm the final ELF compilation uses an `@` response file. |
| `ninja failed with exit code 1` | Find the first `FAILED:` and subsequent diagnostics in `idf_py_stdout_output_*`. Earlier CMake deprecation warnings are usually incidental |
| C2220, C4047 or C4815 from `mpy-cross.exe` | Check the `cl.exe` path. MSVC 14.52 treats these warnings as errors. With no explicit toolset and a 14.5x default, the project prefers an installed 14.44 in the same VS instance. Install v143 14.44, open a fresh PowerShell 7 and activate again |
| `UnicodeEncodeError: 'gbk'` | The script sets `PYTHONUTF8=1` and `PYTHONIOENCODING=utf-8` before IDF activation for captured Python output |
| Missing `patch.exe` or `pycparser` | Check Git for Windows `usr\bin` or synchronize the nested LVGL submodule. TinyUSB uses GNU patch separately from the IDF display patch |
| LCD initialization failure or missing VSYNC fields | Confirm `$env:IDF_PATH` points to the patched tree and check the two files from step 5 |
| Unknown `--board` or disappearing generated files | Return to the repository root containing `idf_ext.py` and wait for concurrent IDE or IDF tasks to finish |
