Add a New Board
===============

:link_to_translation:`zh_CN:[中文]`

A board package lives in a single tree, ``boards/<BOARD>/``: the ESP-VISION files at the top level and the MicroPython ESP32 port files under the ``boards/<BOARD>/port/`` subdirectory. The build projects ``boards/<BOARD>/port/`` onto ``ports/esp32/boards/<BOARD>/`` of the generated MicroPython copy. Start from the ``TEMPLATE`` board.

MicroPython Port Side
---------------------

In ``boards/<BOARD>/port/``:

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - File
     - Purpose
   * - ``mpconfigboard.cmake``
     - ``IDF_TARGET`` value and ``SDKCONFIG_DEFAULTS`` chain.
   * - ``mpconfigboard.h``
     - MicroPython feature flags and USB strings.
   * - ``sdkconfig.board``
     - Board-specific ESP-IDF Kconfig overrides.
   * - ``partitions-*.csv``
     - Partition table.
   * - ``board.json``, ``board.md``
     - Upstream board manifest metadata.

ESP-VISION Side
---------------

In ``boards/<BOARD>/``:

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - File
     - Purpose
   * - ``boardconfig.h``
     - Pin assignments and board runtime constants.
   * - ``imlib_config.h``
     - OpenMV ``imlib`` feature switches.
   * - ``manifest.py``
     - Frozen Python modules.
   * - ``camera.c``
     - Board-specific camera backend.
   * - ``display.c``
     - LCD panel and backlight implementation.
   * - ``sdcard.c``
     - SD card power and card-detect implementation.

The shared ``micropython.cmake`` reads the selected board's optional ``boards/<BOARD>/board.cmake`` before choosing sources. It picks up board-specific ``camera.c``, ``display.c`` and ``sdcard.c`` implementations when present. Camera and touch support default to enabled. On a board without either device, follow ``LABPLUS_Z20`` and set these options in its own ``board.cmake``.

.. code-block:: cmake

   set(ESP_VISION_ENABLE_CAMERA OFF)
   set(ESP_VISION_ENABLE_LCD_TOUCH OFF)

This removes the ``sensor`` and ``lcd_touch`` bindings while retaining display and screen capture. Disable USB video separately with ``#define MICROPY_HW_USB_UVC (0)`` in ``port/mpconfigboard.h``. ESP32-S3 boards using the camera driver declare ``espressif/esp32-camera`` in their own ``idf_component.yml``, as in ``ESP32_S3_EYE``.

Build and Flash
---------------

.. code-block:: bash

   idf.py --board <NEW_BOARD> -p /dev/ttyACM0 build flash monitor

.. note::

   This page is a starting outline. Detailed bring-up steps (sensor selection, PPA configuration, display timing) will be expanded.
