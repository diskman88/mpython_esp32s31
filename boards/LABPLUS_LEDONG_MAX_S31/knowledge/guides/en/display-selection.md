# Choosing a display path on Ledong Max S31

Only one owner can drive the LCD at a time. Inspect initialization and helpers in existing code and reuse its display path. Image processing and host preview alone need no LCD.

For existing projects, check whether the firmware supports ``display.owner()``. It reports ``None`` (including the boot splash), ``"display"`` or ``"lvgl"`` and excludes standalone touch handles. Reuse existing handles and let their creator release them. New programs can skip this query.

- For drawing, text, QR codes, photos, camera preview or detection boxes, default to ``image.Image`` and ``display.Display()``. Refresh with ``lcd.write(img)``. Use ``lcd_touch.Touch()`` for raw input. Use ``image.load()`` for photos. See ``drawing``, ``image_load`` and ``camera``.
- For a player, buttons, sliders, menus or independently updated widgets, prefer ``lvgl_port.init()`` and ``lvgl``. Confirm ``display.lvgl`` is enabled and retrieve ``lvgl_controls``. Update widget properties and let LVGL refresh.
- For camera and controls together, bind a persistent RGB565 buffer to ``lv.canvas`` and call ``preview.invalidate()`` after ``sensor.snapshot(pixels)``. Lay out labels and buttons independently. Check camera availability and the ``lvgl_camera`` example.
- While LVGL is active, ``image.Image`` can still process pixels. Never open ``display.Display()``, call ``lcd.write()`` or open ``lcd_touch.Touch()`` separately. Check imported helpers for implicit device initialization.
- To switch, release the current owner in the main loop’s ``finally`` block. Close any direct touch and display handles with ``tp.deinit()`` and ``lcd.deinit()``. For LVGL call ``lvgl_port.deinit()`` outside widget callbacks. Initialize the next path only after successful cleanup.

## Inspecting a running LVGL UI

Check for `lvgl_port.flush` with `get_firmware_api`. On Ledong Max S31 builds with this API, Device Core `capture({source: 'screen', format: 'jpeg'})` captures the latest completed screen with buttons, text and canvas pixels. Leave the application and LCD ownership unchanged. Retry `DISPLAY_NOT_READY` after the first refresh during startup. Camera capture cannot verify the UI.

For an independently running application use the passive CLI `capture screen` or set `probeRepl: false` when connecting Device Core. A normal REPL probe can interrupt the application. During Python execution on the same session, concurrent capture returns `DEVICE_BUSY`. Listen for `preview` events on that session if the application calls `lvgl_port.flush()`. Leave the application running.

For repeated previews, see `lvgl_preview`. Yield to LVGL and call `lvgl_port.flush()` every 500 ms in the main loop, outside callbacks. It returns `False` before the first frame. A `True` result still permits dropped frames under backpressure or without a subscriber. `img.flush()` sends only the pixels of that image.

These are static selection rules. Check the firmware version, capabilities and available examples. If LVGL is disabled or unconfirmed, a direct canvas with manual touch handling may suffice for a simple UI. Verify support first if LVGL is explicitly required.
