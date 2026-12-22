display -- LCD Output
=====================

:link_to_translation:`zh_CN:[中文]`

The ``display`` module drives the board LCD. Construct one :py:class:`ESP32Display` (aliased as ``display.Display``) and push frames to it with :py:meth:`ESP32Display.write`.

Use ``image`` and ``display`` for direct drawing. To diagnose existing code, call ``display.owner()``. It returns ``None`` for an unclaimed panel (including the boot splash), ``"display"`` for direct display or ``"lvgl"`` for an LVGL lease. This read-only query neither opens nor releases devices and does not report standalone touch handles. New programs can skip it.

Reuse existing handles. Only the creator should release a resource. After constructing another ``Display``, only the newest handle can operate the panel. Superseded handles raise ``OSError``. Close standalone touch and display handles before starting LVGL. To switch back, call ``lvgl_port.deinit()`` outside callbacks. Handle cleanup failures before starting another path.

LVGL UI debugging
-----------------

On Ledong Max and Z20 builds with ``lvgl_port.flush()``, request ``capture screen`` from the host for a single UI inspection without editing the program. For repeated previews, call ``lvgl_port.flush()`` from the main loop after ``lvgl_port.init()``. Yield time for LVGL to refresh first. See ``example/06-Peripherals/05-LVGL/lvgl_preview.py``.

The call offers the latest completed screen to the preview channel. It returns ``False`` before the first frame. A ``True`` result allows skipped delivery when no consumer is listening or the queue is busy. Calling before initialization, during an LVGL timer handler callback or encountering a preview error raises ``OSError``. Keep the existing LCD owner. ``img.flush()`` publishes only that image's pixels.

Camera Preview
--------------

.. code-block:: python

   import sensor, display

   sensor.reset()
   try:
       sensor.set_pixformat(sensor.RGB565)
       sensor.set_framesize(sensor.QVGA)
       lcd = display.Display()
       try:
           while True:
               lcd.write(sensor.snapshot(), fit=True)
       finally:
           lcd.deinit()
   finally:
       sensor.shutdown()

With ``fit=True``, the source image is scaled to fit the panel while preserving the display driver's default placement behavior. Create the display once and reuse it; creating another handle transfers panel ownership.

Drawing into a Reusable Image
-----------------------------

For application-generated graphics, allocate a regular RGB565 image buffer once, update it, and pass it to ``lcd.write()``:

.. code-block:: python

   import display, image

   lcd = display.Display()
   canvas = image.Image(lcd.width(), lcd.height(), image.RGB565)
   canvas.draw_rectangle(0, 0, canvas.width(), canvas.height(), color=(6, 8, 18), fill=True)
   canvas.draw_string(20, 20, "ESP-VISION", color=(255, 255, 255), scale=2)
   lcd.write(canvas, fit=False)

Keep and redraw the same ``Image`` when producing later frames. The display driver copies its pixels to the panel; the image does not need to be allocated in the driver's framebuffer.

Position, Scale, and Crop
-------------------------

Use ``x`` and ``y`` for placement, ``x_scale`` and ``y_scale`` for explicit scaling, and ``roi`` to display only a source region:

.. code-block:: python

   img = sensor.snapshot()
   lcd.write(
       img,
       x=20,
       y=10,
       x_scale=0.5,
       y_scale=0.5,
       roi=(40, 30, 160, 120),
       fit=False,
   )

When ``fit=False``, the explicit position and scale values control the output. The ROI is expressed in source-image coordinates as ``(x, y, width, height)``; reducing the ROI also reduces the amount of image data sent to the display pipeline.

Backlight and Cleanup
---------------------

.. code-block:: python

   lcd = display.Display(backlight=80)
   print("panel:", lcd.width(), "x", lcd.height())
   lcd.backlight(30)
   lcd.clear()
   lcd.deinit()

Backlight values are percentages from 0 to 100. Call ``deinit()`` when an application permanently releases the display; do not write frames after the driver has been deinitialized.

.. seealso::

   Runnable example: ``example/06-Peripherals/01-Display/lcd_preview.py``.

.. include:: _generated/display.rst
