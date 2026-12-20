# Labplus firmware development

[Self-hosted distribution, plugin updates and model inventory](release/README.md)

[中文](README_ZH.md) · [Windows setup and build](../windows/README.md) · [Models and inference](ML.md) · [Shared driver inventory](../../modules/labplus/README.md)

For firmware contributors and coding agents working in this repository. Examples assume `LABPLUS_LEDONG_MAX_S31`. For each new board confirm the chip, IDF release, Flash layout, PSRAM, schematic and fitted devices before enabling shared features.

## Source map

| Change | Start here | Contract |
| --- | --- | --- |
| Board, buses, screen, touch and codec | `boards/<BOARD>/bmgr/`, `boardconfig.h`, `port/` | Board Manager YAML and setup code describe wiring, addresses, power and timing. Check the effective sdkconfig after editing defaults. |
| Module selection | `boards/<BOARD>/board.cmake`, `manifest.py` | Select native features in CMake and freeze Python modules explicitly. Modules under `modules/labplus/` import directly, e.g. `import sht20`. |
| Shared Python driver | `modules/labplus/<device>.py` | Accept a bus or native GPIO. Add drivers for protocol, conversion or timing. Create lazy onboard instances in the board's `mpython.py`. |
| Native features | `modules/py_*.c`, `modules/py_*.cpp`, `platform/` | Bindings convert Python objects. Platform code owns algorithms, hardware and lifetimes. `stubs/` describes the API for tooling. |
| Assets and usage | `models/`, `example/`, `docs/{en,zh_CN}/` | Document paths, wiring, cleanup and failure modes. Copy selected models to the board filesystem. |
| User-facing capabilities | [Knowledge maintenance](../../knowledge/README.md) | Update board inventory, dependencies, examples and hardware constraints. Validate against built firmware. Keep internal tooling and personal settings separate. |

## Porting and integrating upstream changes

1. Start from a board with the same chip and similar buses. Define `boards/<BOARD>/`, verify `idf_ext.py` support, `overlay/component_yml/` dependency conditions, `port/mpconfigboard.cmake` defaults and partitions. Reassess S31 LCD patches, ADC, GPIO and memory settings for S3 and P4.
2. Set switches such as `ESP_VISION_ENABLE_GC0328`, `ESP_VISION_ENABLE_RFID` and `ESP_VISION_ENABLE_AUDIO` before including `cmake/labplus.cmake` from `board.cmake`. Dependencies are collected before Board Manager generation. The common `micropython.cmake` calls `esp_vision_configure_board_modules()` once the platform target exists. Speech and Xiaozhi require audio. Verify manifests, Kconfig, model partitions and Python helpers separately. Experimental LVGL is still board gated.
3. To opt into shared cleanup, define `ESP_VISION_BOARD_SOFT_RESET` as `esp_vision_labplus_soft_reset` in `boardconfig.h`. While the VM and I²C are live, `platform/labplus_reset.c` shuts down enabled LVGL, stops motors through the loaded STM8 module, releases onboard RFID and cleans up audio. Handle partial initialization and repeated teardown.
4. Use an external build directory and build only the target under test. Prefer board configuration, shared components and `overlay/micropython/`. Leave `managed_components`, generated Board Manager files and `build/micropython` untouched. Verify pinned submodules and IDF patch compatibility.
5. Before integrating upstream, inspect the checkout and submodules and save uncommitted changes separately. These commands compare fetched commits only. Also inspect `git diff` and untracked files. Check dependencies, submodules and board generation first, then `machine_i2c.c` ownership, `py_image.c` APIs, `platform/main.c` reset order, display and storage mounts. Compare behavior when both sides added a file. Build and test even after a clean merge.

```powershell
git status --short --branch
git submodule status --recursive
$Upstream = Read-Host 'Fetched Espressif branch or commit'
$Base = git merge-base HEAD $Upstream
if ($LASTEXITCODE) { throw 'No common ancestor' }
git diff --stat "$Base..$Upstream"
git diff --stat "$Base..HEAD"
```

## Resource ownership

- Resolve a case label once with `mpython.PIN_MAP["P0"]`. P0 maps to GPIO42 on this board. Bare numbers, `IO24` and `GPIO24` are native. Check pin reservations and electrical limits before using `machine.Pin`, `machine.ADC` and `machine.PWM`.
- `mpython.i2c()` reuses I²C0 on SCL GPIO24 (P19) and SDA GPIO25 (P20). Leave the shared bus configured and live. For address conflicts consider `machine.I2C(1, scl=..., sda=...)` or `machine.SoftI2C` on available pins. Check pull-ups, voltage, clock and required methods. Only the owner releases a private bus.
- Onboard motion, light, pressure, magnetometer and motor controller use `QMI8658`, `LTR308`, `SPL06`, `MMC5603` and `STM8` respectively. Use `mpython` for onboard defaults or pass a bus for external devices. After changing range wait for a fresh sample and check for about 1 g at rest. Check mechanical safety before running motors.
- Onboard `mpython.rfid` and external hardware I²C readers share `rfid.Reader`. Board Manager configures ADC/DAC, I²S and codec for `audio`. Control retries are scoped to `platform/audio_i2c.c`. Test playback, pause, resume, recording, replay and repeated shutdown. Investigate power, clock, address and shared bus load on I²C failures.
- Shared GC0328 code lives under `platform/sensors/gc0328/`. Board `camera.c` adapts capture and wiring. If `sensor.reset()` fails check the installed sensor, ribbon, power, clock and sensor ID. Test inference and display independently with a static image.

## LCD, audio and performance

| Goal | Method |
| --- | --- |
| Camera overlays, images and QR | Draw on `sensor.snapshot()` or `image.load()` output. Use `lcd.write(img)` for the panel and `img.flush()` for preview. `image.load` uses `modules/_image_codec.py`. Check path, PNG depth and baseline JPEG encoding. |
| Widgets, touch and players | LVGL owns the LCD after `lvgl_port.init()`. Use `lvgl_port.flush()` for preview. Keep camera canvas backing storage live. |
| Restart or switch | Check `display.owner()`. Keep one owner. Release with `lcd.deinit()` or `lvgl_port.deinit()` in `finally`. Test initial startup, repeated opens, switching and VM resets. |
| Good capture, shifted panel | Compare edge colors and tick marks across cold boot and repeated opens. Look for wrap and cumulative shifts. Software capture misses bus timing. S31 patches handle PARLIO VSYNC and DMA stop with queue cleanup separately. |
| LVGL with GMF | Test both initialization orders. Check largest contiguous internal RAM block and PSRAM at idle, playback, recording and shutdown. S31 `sdkconfig.s31_ledong_max` sets `SPIRAM_MALLOC_ALWAYSINTERNAL` to 0 and `SPIRAM_MALLOC_RESERVE_INTERNAL` to 65536. Check task stacks, DMA and fragmentation when allocations have internal memory constraints. |

## Wireless features and application space

Ledong Max enables MicroPython BLE and ESP-NOW in `port/mpconfigboard.h` and includes the NimBLE defaults in `port/mpconfigboard.cmake`. The static GATT counters in `port/sdkconfig.s31_ledong_max` match the initialization order in the pinned MicroPython port. `board.cmake` optimizes the Bluetooth component for size with `-Os`. Only the ESP-NOW binding includes `platform/espnow_idf6.h`. IDF 6 sets rates per peer. This binding uses the default rate and rejects global `config(rate=...)`. Recheck this adapter when upgrading MicroPython.

Check the final image against the `factory` partition in `port/partitions-16MiB-esp-vision.csv`. Verify BLE advertising and scanning APIs, plus both frozen `espnow` and native `_espnow`. One board can check initialization, timeouts and cleanup. Test transmission and reception with a compatible peer.

## Verification and delivery

Activate the [Windows environment](../windows/README.md). Check the target, first build error, image size and partition table. Run relevant host checks and `python tools/ci/check_repository_hygiene.py`. Review both documentation languages and examples. Update only a matching application over USB-Serial-JTAG or qualified OTG. Verify device identity and storage mounts. Preserve storage on errors. Test individual features, combinations, reopen and soft reset, and distinguish software output from physical behavior. Review staged changes and changelog per [repository rules](../../AGENTS.md). Keep artifacts and scratch work in the external `ESP_VISION_WORK_DIR`.
