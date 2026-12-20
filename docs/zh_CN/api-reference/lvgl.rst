LVGL（实验性）
==============

:link_to_translation:`en:[English]`

可选的 LVGL 集成提供基于 LVGL 9.5.0 生成的 ``lvgl`` Python 模块和 ``lvgl_port`` 开发板集成，使用 ``esp_lvgl_port`` 2.9.2。目前仅支持乐动掌控Max。此板型默认启用两个模块。需要精简固件时，可传入 ``-D ESP_VISION_ENABLE_LVGL_EXPERIMENTAL=OFF`` 关闭。显式设置会保留在该构建目录的 CMake 缓存中。

先初始化绑定和解析器子模块，再使用 ESP-IDF 6.1 和仓库外的构建目录：

.. code-block:: bash

   git submodule update --init lib/lv_binding_micropython
   git -C lib/lv_binding_micropython submodule update --init pycparser
   export ESP_VISION_WORK_DIR="${ESP_VISION_WORK_DIR:-${TMPDIR:-/tmp}/esp-vision}"
   mkdir -p "$ESP_VISION_WORK_DIR/tmp"
   export TMPDIR="$ESP_VISION_WORK_DIR/tmp" TMP="$ESP_VISION_WORK_DIR/tmp" TEMP="$ESP_VISION_WORK_DIR/tmp"
   idf.py --board LABPLUS_LEDONG_MAX_S31 -B "$ESP_VISION_WORK_DIR/build/LABPLUS_LEDONG_MAX_S31_LVGL" -D ESP_VISION_ENABLE_LVGL_EXPERIMENTAL=ON build

创建控件前调用 ``lvgl_port.init()``。开机画面会自动让出屏幕。若应用已创建 ``display.Display`` 实例，请先调用该实例的 ``deinit()``。该函数初始化 480×854 显示屏和指针输入，并在 MicroPython VM 中调度 LVGL 处理。``lvgl_port.deinit()`` 释放移植层、显示和触摸资源；不能从 LVGL 回调中调用。反初始化后不要继续使用属于该显示屏的控件或其他对象。软复位也会释放资源。移植层运行期间独占显示和触摸设备，使用独立的 ``display`` 或 ``lcd_touch`` API 前应先释放它们。

LVGL 默认字体为内置的 22 像素 ``heiti_22`` 字体。它包含该字体提供的字形，并不覆盖全部 Unicode 字符；``example/06-Peripherals/05-LVGL/lvgl_chinese.py`` 展示中文文本和触摸交互。

乐动掌控Max 的标准分区表为应用分配 ``0x87D000`` 字节，Flash 文件系统从 ``0x88D000`` 开始。切换布局前备份文件并确认分区表。只烧录应用不会更改分区或迁移文件。存储挂载失败时请先查看 :doc:`../storage/index`。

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

``example/06-Peripherals/05-LVGL/`` 包含最小欢迎页和时钟示例，以及带触摸回调的计数器和滑条示例。``example/06-Peripherals/lvgl_button.py`` 是精简的单按钮触摸回调示例。生成的 API 命名约定见 `上游绑定 <https://github.com/lvgl/lv_binding_micropython>`__。VM 会报告回调异常；显示或触摸 I/O 错误会停止调度 LVGL 处理并报告 ``OSError``。出现错误后，应先释放移植层再重试。此集成仍为实验性功能，生成的全部 LVGL API 尚未经过真机验证。

从文字到触摸按钮
----------------

先运行上面的程序，确认屏幕中央出现 Hello LVGL。按 Ctrl-C 退出后再运行下面的例子。屏幕是最外层的容器，按钮放在屏幕中，文字标签放在按钮中。调用 ``center()`` 时，控件会相对自己的父容器居中。

.. literalinclude:: ../../../example/06-Peripherals/lvgl_button.py
   :language: python

``set_size(240, 120)`` 按像素设置按钮的宽度与高度。``add_event_cb`` 的三个参数依次是回调函数、要监听的事件和用户数据。点击一次按钮，文字应从 Touch me 变为 Clicked!。回调只更新文字和位置。主循环定期休眠，退出时由 ``finally`` 释放显示和触摸设备。
