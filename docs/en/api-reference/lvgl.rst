LVGL (experimental)
===================

:link_to_translation:`zh_CN:[中文]`

The optional LVGL integration provides the generated ``lvgl`` Python module from LVGL 9.5.0 and the ``lvgl_port`` board integration, using ``esp_lvgl_port`` 2.9.2. It currently supports only LABPLUS Ledong Max S31. This board enables both modules by default. Pass ``-D ESP_VISION_ENABLE_LVGL_EXPERIMENTAL=OFF`` to omit them. An explicit setting persists in the CMake build directory.

Initialize the binding and its parser submodule, then build with ESP-IDF 6.1 using an external build directory:

.. code-block:: bash

   git submodule update --init lib/lv_binding_micropython
   git -C lib/lv_binding_micropython submodule update --init pycparser
   export ESP_VISION_WORK_DIR="${ESP_VISION_WORK_DIR:-${TMPDIR:-/tmp}/esp-vision}"
   mkdir -p "$ESP_VISION_WORK_DIR/tmp"
   export TMPDIR="$ESP_VISION_WORK_DIR/tmp" TMP="$ESP_VISION_WORK_DIR/tmp" TEMP="$ESP_VISION_WORK_DIR/tmp"
   idf.py --board LABPLUS_LEDONG_MAX_S31 -B "$ESP_VISION_WORK_DIR/build/LABPLUS_LEDONG_MAX_S31_LVGL" -D ESP_VISION_ENABLE_LVGL_EXPERIMENTAL=ON build

Call ``lvgl_port.init()`` before creating widgets. The boot splash yields the panel automatically. If the application opened a ``display.Display`` instance, call its ``deinit()`` first. It initializes the 480×854 display and pointer input and schedules LVGL processing on the MicroPython VM. ``lvgl_port.deinit()`` releases the port, display and touch resources; it cannot be called from an LVGL callback. Stop using widgets and other objects belonging to the display after deinitialization. A soft reset also releases the resources. The display and touch are exclusively owned while the port is active, so release them before using the separate ``display`` or ``lcd_touch`` APIs.

The default LVGL font is the built-in 22-pixel ``heiti_22`` font. It includes the glyphs in the supplied font, not every Unicode character; ``example/06-Peripherals/05-LVGL/lvgl_chinese.py`` demonstrates Chinese text and touch input.

The Ledong Max S31 partition layout reserves 8 MiB for the application and places the Flash filesystem at ``0x810000``. Earlier builds used a 7 MiB application partition and placed the filesystem at ``0x710000``. The larger application overlaps the old filesystem, and updating the partition table does not migrate data. Back up and migrate any needed files before installing the new layout. App-only flashing is not sufficient to install this layout. The board's Flash auto-format policy may initialize a filesystem when none is detected; see :doc:`../storage/index` and do not format storage to resolve a failed mount.

.. code-block:: python

   import time
   import lvgl as lv
   import lvgl_port

   lvgl_port.init()
   try:
       label = lv.label(lv.screen_active())
       label.set_text("Hello LVGL")
       label.center()
       while True:
           time.sleep_ms(100)
   finally:
       lvgl_port.deinit()

See ``example/06-Peripherals/05-LVGL/`` for minimal welcome-screen and clock examples, plus touchscreen counter and slider callbacks. ``example/06-Peripherals/lvgl_button.py`` is a compact single-button touch callback. Refer to the `upstream binding <https://github.com/lvgl/lv_binding_micropython>`__ for generated API conventions. Callback exceptions are reported by the VM; display or touch I/O errors stop scheduled LVGL processing and are reported as an ``OSError``. After an error, release the port before retrying. The integration is experimental and the entire generated LVGL API has not been validated on hardware.

From a label to a touch button
------------------------------

Run the first program and check that Hello LVGL appears in the center of the screen. Press Ctrl-C before running the next example. The screen contains the button, and the button contains the label. Each call to ``center()`` positions a widget relative to its parent.

.. literalinclude:: ../../../example/06-Peripherals/lvgl_button.py
   :language: python

``set_size(240, 120)`` sets the button width and height in pixels. The arguments to ``add_event_cb`` are the callback, the event filter and user data. Tap the button to change Touch me to Clicked!. The callback only updates the label and its position. The main loop sleeps periodically and the ``finally`` block releases the display and touch devices on exit.
