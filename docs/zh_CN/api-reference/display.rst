display -- LCD 显示
===================

:link_to_translation:`en:[English]`

``display`` 模块驱动开发板上的 LCD。创建一个 :py:class:`ESP32Display`\ （别名为 ``display.Display``\ ），并用 :py:meth:`ESP32Display.write` 把图像帧送到屏幕。

普通绘图只需 ``image`` 和 ``display``。调试已有程序时可用 ``display.owner()`` 只读查询 LCD。返回 ``None`` 表示无应用占用（包括只显示开机图），``"display"`` 表示普通显示，``"lvgl"`` 表示 LVGL 已接管面板。查询不会初始化或释放设备，也不反映独立触摸设备的占用情况。新程序无需先查询。

复用现有对象，只有创建资源的代码负责释放。重复创建 ``Display`` 后仅最新对象可操作屏幕，过期对象会抛出 ``OSError``。切换到 LVGL 前释放独立触摸对象及普通显示对象。切回普通显示前在回调外调用 ``lvgl_port.deinit()``。释放失败时先处理错误，不要继续初始化其他路径。

LVGL 界面调试
--------------

在支持 ``lvgl_port.flush()`` 的乐动掌控Max 和 Z20 上，单次检查界面可从上位机请求 ``capture screen``，无需修改程序。连续预览时，在 ``lvgl_port.init()`` 后从主循环调用 ``lvgl_port.flush()``。先让出执行时间给 LVGL 刷新，示例见 ``example/06-Peripherals/05-LVGL/lvgl_preview.py``。

该函数提交最近完成刷新的屏幕，首帧未就绪返回 ``False``。``True`` 表示有完整帧并已交给预览通道，无接收方或队列繁忙时仍可能跳过发送。未初始化、在 LVGL 定时处理回调中调用或预览出错时抛出 ``OSError``。不要为抓屏创建普通显示对象。``img.flush()`` 只提交该图像自身的像素。

摄像头预览
----------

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

使用 ``fit=True`` 时，源图像会缩放以适配屏幕，并沿用显示驱动的默认放置方式。显示对象应只创建一次并持续复用；重复创建会转移屏幕控制权。

复用 Image 绘制内容
-------------------

如果应用需要自行绘制图形，可以创建一个普通的 RGB565 图像缓冲区并重复更新，再传给 ``lcd.write()``：

.. code-block:: python

   import display, image

   lcd = display.Display()
   canvas = image.Image(lcd.width(), lcd.height(), image.RGB565)
   canvas.draw_rectangle(0, 0, canvas.width(), canvas.height(), color=(6, 8, 18), fill=True)
   canvas.draw_string(20, 20, "ESP-VISION", color=(255, 255, 255), scale=2)
   lcd.write(canvas, fit=False)

后续帧可以继续修改并复用同一个 ``Image``。显示驱动会将图像像素写入屏幕；图像无需分配在显示驱动的帧缓冲区中。

定位、缩放与裁剪
----------------

使用 ``x`` 和 ``y`` 设置显示位置，使用 ``x_scale`` 和 ``y_scale`` 显式缩放，并通过 ``roi`` 仅显示源图像中的指定区域：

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

当 ``fit=False`` 时，输出由显式指定的位置和缩放比例控制。ROI 使用源图像坐标，格式为 ``(x, y, width, height)``。``write()`` 每次都会合成完整画面，未覆盖的区域填黑。与屏幕同尺寸的 RGB565 图像从原点开始原比例显示时，驱动直接复制像素。

局部刷新
--------

要保留变化区域以外的画面，可调用 ``lcd.update()``。继续复用上例中与屏幕同尺寸的 RGB565 画布，画布坐标与屏幕坐标一一对应。

.. code-block:: python

   canvas.draw_rectangle(20, 60, 80, 8, color=(80, 220, 180), fill=True)
   lcd.update(canvas, roi=(20, 60, 80, 8))

   canvas.draw_rectangle(20, 60, 80, 8, color=(6, 8, 18), fill=True)
   canvas.draw_rectangle(20, 80, 80, 8, color=(80, 220, 180), fill=True)
   lcd.update(canvas, regions=[(20, 60, 80, 8), (20, 80, 80, 8)])

``roi`` 和 ``regions`` 二选一。每个矩形用包含四个整数的元组或列表 ``(x, y, width, height)`` 表示，宽高必须为正，范围不能超出屏幕。``regions`` 接受含 1 至 16 个矩形的元组或列表。驱动会在绘制前检查整批参数。如果传输中途失败，屏幕可能只显示部分结果。再次局部刷新或截屏前，先用 ``lcd.write(canvas)`` 或 ``lcd.clear()`` 恢复完整画面。

在 Z20 等 SPI 屏幕上，总线只传输选中区域的像素。320 × 240 的 RGB565 整帧有 153,600 字节，80 × 8 的进度条只需 1,280 字节，均未计入设置窗口的命令。连续扫描的 RGB 和 MIPI DSI 视频屏可减少帧缓冲拷贝，屏幕链路仍然传输整帧。截屏取自最近一次成功提交的完整画面，包含已完成的局部更新。

窄矩形需要分段传输时，SPI 驱动可在 DMA 读取上一条数据的同时打包下一条。按需申请最多两块各 4092 字节的缓冲，内存不足时回退到单缓冲或逐行传输。函数等待最后一次传输结束才返回。需要同步恢复字节序的屏幕无法把打包和 DMA 传输重叠起来。

背光与资源释放
--------------

.. code-block:: python

   lcd = display.Display(backlight=80)
   print("panel:", lcd.width(), "x", lcd.height())
   lcd.backlight(30)
   lcd.clear()
   lcd.deinit()

背光值为 0 到 100 的百分比。应用永久释放显示设备时应调用 ``deinit()``；驱动反初始化后不得继续写入图像帧。

.. seealso::

   可运行示例：``example/06-Peripherals/01-Display/lcd_preview.py``\ 。

.. include:: _generated/display.rst
