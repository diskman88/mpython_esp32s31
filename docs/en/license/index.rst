Licensing
=========

:link_to_translation:`zh_CN:[中文]`

This chapter is the single reference for how licensing works across ESP-VISION. It is developer guidance, not legal advice; the license text and source-file headers for the exact version in use remain authoritative.

ESP-VISION's own code (``platform/``, most of ``modules/``, ``boards/``, and build files) is released under Apache License 2.0, recorded in the repository-level ``LICENSE``. Vendored and third-party code keeps the license declared by its own source files, SPDX identifiers, or upstream license; the repository-level ``LICENSE`` does not override or replace those.

License Inventory
-----------------

The following table lists the direct dependencies most relevant to redistribution. It is not a complete inventory of transitive dependencies.

.. list-table::
   :header-rows: 1
   :widths: 22 26 32 20

   * - Project or code
     - Local path
     - Role in ESP-VISION
     - License
   * - Ledong mPython built-in icons
     - ``assets/ledong_icons.dat``, ``assets/ledong_icons.LICENSE.txt``
     - Original PNG icon artwork and reference icon IDs from the reference project
     - The copyright holder authorized ESP-VISION to use and distribute the icons; see the accompanying permission notice
   * - `Source Han Sans <https://github.com/adobe-fonts/source-han-sans>`__
     - ``assets/heiti_20.c``, ``assets/heiti_21.c``, ``assets/heiti_22.c``, ``assets/heiti_24.c``, ``assets/OFL-Source-Han-Sans.txt``
     - User-supplied generated LVGL bitmap fonts; source filename identifies Source Han Sans SC Medium
     - SIL Open Font License 1.1; copyright and license text in the accompanying file
   * - `esptool-js 0.7.1 <https://github.com/espressif/esptool-js/tree/v0.7.1>`__
     - ``host/device-core/package.json`` dependency; loaded lazily by ``src/rom_loader.js``
     - Shared browser Web Serial / Node ROM backend; upstream ``src/targets/stub_flasher/README.md`` identifies esp-flasher-stub v1.2.2 (set 2)
     - Apache-2.0 (installed package ``LICENSE``); stub binaries dual Apache-2.0/MIT. Installed as a dependency; per-instance adapters do not modify upstream source. Transitive pako retains its MIT/Zlib notices; atob-lite retains MIT.
   * - @serialport/bindings-cpp 13.0.0; Koffi 2.16.3
     - ``host/device-core/package.json`` optional dependencies; CLI/plugin native bundles
     - Native serial access and Linux USJ modem controls; original npm prebuilds and loaders
     - MIT; original package licenses and Koffi Node API/cnoke notices retained in portable bundles
   * - Device Core host SDK
     - ``host/device-core``
     - EV-MUX v4 host communication, Python, resource files, discovery and images
     - Apache-2.0 (``host/device-core/LICENSE``); historical MIT notices in ``NOTICE``
   * - Device-side camera/LCD test fixture
     - ``host/device-core/tests/fixtures/device-checks.py``
     - Hardware acceptance functions migrated from the firmware tests; included in the npm package for shared hardware checks
     - Apache-2.0 (original notice retained)
   * - `sync-pr-to-gitlab <https://github.com/espressif/sync-pr-to-gitlab>`__ (6ea5db6)
     - ``.github/actions/sync-pr-to-gitlab``
     - GitHub PR to GitLab MR synchronization, adapted to remove Jira-specific metadata; original Python copyright and license notice retained
     - Apache-2.0
   * - `MicroPython <https://github.com/micropython/micropython>`__ v1.28.0
     - ``lib/micropython``
     - Python runtime and ESP32 port baseline
     - MIT
   * - `micropython-lib <https://github.com/micropython/micropython-lib>`__ ntptime
     - ``lib/micropython/lib/micropython-lib/micropython/net/ntptime``
     - NTP client frozen into the Ledong Max S31 firmware
     - MIT; upstream license text in ``lib/micropython/lib/micropython-lib/LICENSE``
   * - Labplus mPython sensor compatibility
     - ``boards/LABPLUS_LEDONG_MAX_S31/ledong_sensors.py``
     - Motion and magnetic interfaces adapted from the reference mPython board module; light interface adapted from the existing ESP-VISION driver
     - MIT; upstream attribution and permission notice retained in the source
   * - Ledong Max S31 extension interfaces
     - ``boards/LABPLUS_LEDONG_MAX_S31/{mpython,servo,hcsr04}.py``
     - Independent implementations referencing APIs in labplus-cn/labplus_mpython_esp32s3 at a88e7ad0. Upstream ``port/boards/labplus_Ledong_v2/modules/{mpython,servo}.py`` declare MIT and ``port/modules/hcsr04.py`` declares Apache-2.0.
     - Apache-2.0 for the local implementations
   * - Ledong Max S31 classroom extensions
     - ``boards/LABPLUS_LEDONG_MAX_S31/extensions/``
     - Education, peripherals, UART, networking and graphics. See :doc:`/target-support/labplus` for reference interfaces and notices.
     - Apache-2.0 for independent implementations. Adapted ``adafruit_miniqr.py`` from Labplus a88e7ad0 retains the MIT license and credits to Kazuhiko Arase, Sam Curren and Adafruit.
   * - micropython-lib extension dependencies
     - ``lib/micropython/lib/micropython-lib/``
     - dht, onewire, ds18x20, neopixel, umqtt.simple, umqtt.robust and dependencies
     - MIT with upstream license and file notices retained.
   * - MicroPython execution and thread adaptations
     - ``overlay/micropython/shared/runtime/pyexec.c``, ``overlay/micropython/ports/esp32/mpthreadport.c``
     - Session origin capture and inheritance based on the pinned upstream files; original copyright and license headers retained
     - MIT
   * - MicroPython composite USB descriptor adaptation
     - ``overlay/micropython/shared/tinyusb/mp_usbd_descriptor.c`` (v1.28.0 baseline)
     - Built-in CDC/MSC/UVC descriptors and speed variants; original upstream header preserved
     - MIT
   * - OV2710 timer lifecycle adaptation
     - ``tools/prepare_ov2710.py``, ``platform/ov2710_lifecycle.inc`` and verbatim ``tools/tests/fixtures/ov2710/upstream.c``; esp_cam_sensor 2.4.0, commit ``8fc931636ffa937c89cab53b53f4ce380190c1a4``
     - Checked build copy of ``sensors/ov2710/ov2710.c`` (SHA-256 ``4a9af395151527b156b1d685c39b298502490f33a8391a641a51ac72b3bc8876``); acknowledge callback shutdown before SCCB release, preserving the original header without editing the managed component
     - Apache-2.0
   * - TinyUSB UVC transfer adaptation
     - ``overlay/micropython/shared/tinyusb/esp_vision_video_transfer.inc``, ``tools/patches/tinyusb-uvc-lifetime.patch``; espressif/tinyusb 0.19.0~3, commit ``ab4a1817907ed865b10a712b5e03e5e0a9902df5``
     - Checked build copy of ``src/class/video/video_device.c``; terminate failed/short ISO frames, separate failure completion, and preserve the original copyright and license headers
     - MIT
   * - `micropython-ulab <https://github.com/v923z/micropython-ulab>`__ 6.12
     - ``lib/ulab``
     - Array and numerical computing
     - MIT
   * - `LVGL <https://github.com/lvgl/lvgl>`__ 9.5.0 and `LVGL MicroPython binding <https://github.com/lvgl/lv_binding_micropython>`__
     - Component Registry and ``lib/lv_binding_micropython``
     - Graphics library and Python binding generator
     - MIT; upstream license notices apply
   * - `esp_lvgl_port <https://components.espressif.com/components/espressif/esp_lvgl_port/versions/2.9.2>`__ 2.9.2
     - Component Registry; ``tools/prepare_lvgl_port.py``, ``tools/prepare_lvgl_display.py`` and verbatim sources in ``tools/tests/fixtures/lvgl_port/``
     - ESP-IDF display and input integration; a checked build copy dispatches LVGL work to the VM
     - Apache-2.0; upstream source header retained
   * - `OpenMV v5.0.0 <https://github.com/openmv/openmv/tree/v5.0.0>`__ ``imlib`` subset
     - ``components/imlib``
     - Image processing and drawing algorithms
     - MIT, with separately licensed files
   * - OpenMV Python binding code
     - ``modules/py_image*``, ``modules/py_helper*``
     - OpenMV-style ``image`` API bindings
     - MIT
   * - OpenMV software JPEG adaptation
     - ``components/imlib/upstream/jpege.c``
     - Initialize the quantizer cache with an invalid sentinel so a first encode at quality 100 initializes its tables; original OpenMV MIT notice retained
     - MIT
   * - OpenMV AprilTag implementation
     - ``components/imlib/upstream/apriltag.c``
     - AprilTag and rectangle detection
     - BSD-2-Clause
   * - `ZXing-C++ <https://github.com/zxing-cpp/zxing-cpp>`__ v3.0.2
     - ``lib/zxing-cpp``
     - 1D barcode reader backend
     - Apache-2.0
   * - `ESP-DL <https://github.com/espressif/esp-dl>`__
     - Component Registry
     - Model inference runtime
     - MIT
   * - `TensorFlow Lite Micro / esp-tflite-micro <https://github.com/espressif/esp-tflite-micro>`__
     - Component Registry
     - TensorFlow Lite Micro inference runtime
     - Apache-2.0
   * - `esp_new_jpeg <https://github.com/espressif/esp-adf-libs/tree/master/esp_new_jpeg>`__
     - Component Registry
     - Software JPEG codec
     - Espressif MIT (product-scope)
   * - `esp32-camera <https://github.com/espressif/esp32-camera>`__
     - Component Registry
     - Camera driver
     - Apache-2.0
   * - `esp_lcd_st7102 <https://components.espressif.com/components/kevincoooool/esp_lcd_st7102/versions/1.0.4/readme>`__ v1.0.4
     - Component Registry
     - ST7102 LCD panel driver for Ledong Max S31
     - Apache-2.0 in package metadata and LICENSE; source headers also contain usage restrictions
   * - `rc522 <https://components.espressif.com/components/abobija/rc522/versions/4.0.1/readme>`__ v4.0.1
     - Component Registry
     - MFRC522 RFID reader driver for Ledong Max S31
     - Apache-2.0
   * - `esp_codec_dev <https://components.espressif.com/components/espressif/esp_codec_dev/versions/1.6.2/readme>`__ v1.6.2
     - Component Registry
     - ES8390 audio codec driver for Ledong Max S31
     - Apache-2.0
   * - `esp_audio_codec <https://components.espressif.com/components/espressif/esp_audio_codec/versions/2.5.0/readme>`__ v2.5.0
     - Component Registry
     - Opus codec for Ledong Max S31
     - Espressif Modified MIT, restricted to Espressif products; see the component LICENSE
   * - `esp_audio_simple_player <https://components.espressif.com/components/espressif/esp_audio_simple_player/versions/1.0.0~2/readme>`__ v1.0.0~2 and GMF audio, core, I/O and FFT components
     - Component Registry
     - Audio playback pipeline and conversion for Ledong Max S31; includes esp_asrc, esp_audio_effects and esp_muxer
     - Espressif Modified MIT, restricted to Espressif products; see the component LICENSE files
   * - `esp-sr <https://components.espressif.com/components/espressif/esp-sr/versions/2.6.0/readme>`__ v2.6.0
     - Component Registry
     - Speech processing component for Ledong Max S31
     - Espressif MIT, restricted to Espressif products; see the component LICENSE
   * - `esp_xiaozhi <https://components.espressif.com/components/espressif/esp_xiaozhi/versions/0.2.0/readme>`__ v0.2.0 and its MCP, WebSocket and MQTT dependencies
     - Component Registry
     - Xiaozhi protocol and transport for Ledong Max S31
     - Apache-2.0; see the components' license files
   * - `cjson <https://components.espressif.com/components/espressif/cjson/versions/1.7.19~2/readme>`__ v1.7.19~2
     - Component Registry
     - JSON support used by ESP-SR and Xiaozhi
     - MIT
   * - `qmi8658 <https://components.espressif.com/components/waveshare/qmi8658/versions/2.0.2/readme>`__ v2.0.2
     - Component Registry
     - QMI8658 motion sensor driver for Ledong Max S31
     - Apache-2.0 in package license file
   * - `spl06 <https://components.espressif.com/components/ningzixi/spl06/versions/0.1.0/readme>`__ v0.1.0
     - Component Registry
     - SPL06 pressure and temperature sensor driver for Ledong Max S31
     - MIT
   * - `KSDIY S31 4.3 BSP <https://components.espressif.com/components/kevincoooool/ksdiy_s31_43_bsp/versions/0.1.0/readme>`__ v0.1.0
     - Board source
     - 480×800 ST7102 panel initialization profile adapted from OSPTEK
     - Apache-2.0 AND CC-BY-4.0
   * - `esp_lcd_touch_st7123 <https://components.espressif.com/components/espressif/esp_lcd_touch_st7123/versions/1.0.2/readme>`__ v1.0.2
     - Component Registry
     - ST7123 touchscreen driver for Ledong Max S31
     - Apache-2.0
   * - `ESP-IDF <https://github.com/espressif/esp-idf>`__
     - External SDK
     - Build system, drivers, and media components
     - Apache-2.0
   * - `NanoTrack V2 pretrained models <https://github.com/HonglinChu/SiamTrackers/tree/248663fde6bf7c40190cf10ee396d5662919ecd3/NanoTrack/models/nanotrackv2>`__
     - ``models/nanotrack_v2``
     - Locally quantized single-object tracking assets
     - Upstream NanoTrack supplies Apache-2.0 text; separate weight terms not verified (see local README and provenance)

How to Interpret the Licenses
-----------------------------

The repository-level ``LICENSE`` covers original ESP-VISION code and does not override third-party licenses:

- third-party files remain under their original licenses and retain their original copyright and license headers;
- a directory can contain multiple licenses: most ``imlib`` code is MIT while ``apriltag.c`` is BSD-2-Clause;
- permissive licenses such as Apache-2.0, MIT, and BSD generally allow combined distribution, but their copyright, license text, and notice requirements still apply;
- some Espressif components use licenses with product-scope conditions. For example, the current ``esp_new_jpeg`` license text limits use to Espressif products, so it should not be described only as unrestricted generic MIT;
- trademarks, patents, model files, and datasets may have separate terms that cannot be inferred from the source-code license.

Before distributing source or firmware, check at least:

#. the repository-level ``LICENSE``;
#. the ``LICENSE`` in every Git submodule;
#. ``managed_components/*/LICENSE`` from the selected build;
#. SPDX identifiers, license headers, and copyright notices in modified or newly added source files;
#. provenance and terms for non-code assets such as models, fonts, and test images.

OpenMV and GPL Code Paths
-------------------------

Not every optional OpenMV upstream algorithm uses the same license. ESP-VISION sets ``OMV_NO_GPL=1`` in ``micropython.cmake`` and ``components/imlib/CMakeLists.txt`` so GPL-conditioned OpenMV code paths are not compiled. This switch only describes what the default build excludes; it is not an automatic license classification for newly added files.

When changing ``imlib`` feature switches, synchronizing OpenMV upstream code, or adding algorithms, inspect each file's license. Do not infer a license only from the directory containing the file.

Adding Third-Party Code
-----------------------

When adding a third-party package or source file to ESP-VISION:

#. pin a reproducible release or commit;
#. verify the license per file and its compatibility with the intended distribution;
#. preserve upstream copyright, SPDX identifiers, license text, and any required NOTICE;
#. record the source, version, local path, purpose, and license in this inventory;
#. verify that build switches actually exclude code that is not intended for distribution instead of relying on documentation alone;
#. obtain legal review before merging when licensing is unclear or imposes commercial-distribution constraints.

Native binary-upload tests use the system OpenSSL 3 libcrypto (Apache-2.0) as their SHA-256 oracle through a PSA test shim. This is a host-test dependency only; OpenSSL and the shim are not linked into firmware or distributed in the npm package. Firmware uses ESP-IDF PSA Crypto.

The Labplus offline manual uses Sphinx and ``sphinx-rtd-theme`` 3.1.1 (MIT). The generated site includes the theme license.
