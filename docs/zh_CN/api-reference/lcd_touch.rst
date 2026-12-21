lcd_touch -- 触摸输入
=====================

:link_to_translation:`en:[English]`

``lcd_touch`` 模块读取开发板的触摸屏。``Touch()`` 要求开发板已配置触摸硬件，不支持的开发板会抛出 ``OSError``。乐动掌控Max 的内嵌触摸控制器需要 LCD 输出才能扫描：创建 ``Touch()`` 前先初始化 ``display.Display()``，并保持显示运行，直到触摸设备释放后再释放显示。

在乐动掌控Max 上，固件启动时会为共享的 I²C0 总线保留一个板级引用，跨 MicroPython 软复位有效。触摸、音频和摄像头驱动退出时各自释放设备和引用，最后一个外设退出时总线仍保持初始化。此机制不保证总线上的设备始终应答。

读取触摸坐标
------------

.. code-block:: python

   import lcd_touch
   import time

   touch = lcd_touch.Touch()
   try:
       while True:
           points = touch.read()
           if points:
               print(points)
           time.sleep_ms(20)
   finally:
       touch.deinit()

``read()`` 返回由 ``(x, y)`` 像素坐标组成的元组，没有触点时返回 ``()``。坐标遵循开发板的触摸配置；应用需要自行处理图像缩放、裁剪和显示位置对应的坐标转换。

所有权与资源释放
----------------

触摸设备由实例共享。创建新的 ``Touch()`` 会将所有权转移给新实例；旧实例无法继续读取，其 ``deinit()`` 调用也不会释放新实例持有的设备。使用完毕后应调用 ``deinit()``，重复调用是安全的，MicroPython 软复位也会释放设备。

.. seealso::

   可运行示例：``example/06-Peripherals/03-Touch/touch_read.py`` 和 ``example/06-Peripherals/03-Touch/touch_lcd.py``。

在乐动掌控Max 上直接运行 ``touch_lcd.py`` 示例，在屏幕上滑动即可绘制轨迹。按 Ctrl+C 停止并释放触摸和显示设备。

.. include:: _generated/lcd_touch.rst
