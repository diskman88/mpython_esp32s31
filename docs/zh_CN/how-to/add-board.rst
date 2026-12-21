添加新的开发板
==============

:link_to_translation:`en:[English]`

一块开发板的板级包集中在单棵目录树 ``boards/<BOARD>/`` 中：顶层为 ESP-VISION 文件，``boards/<BOARD>/port/`` 子目录为 MicroPython ESP32 移植文件。构建时会将 ``boards/<BOARD>/port/`` 投射到生成的 MicroPython 副本的 ``ports/esp32/boards/<BOARD>/``。建议从 ``TEMPLATE`` 板开始。

MicroPython 移植侧
------------------

位于 ``boards/<BOARD>/port/``：

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - 文件
     - 用途
   * - ``mpconfigboard.cmake``
     - ``IDF_TARGET`` 配置值与 ``SDKCONFIG_DEFAULTS`` 链。
   * - ``mpconfigboard.h``
     - MicroPython 功能开关与 USB 字符串。
   * - ``sdkconfig.board``
     - 板级 ESP-IDF Kconfig 覆盖项。
   * - ``partitions-*.csv``
     - 分区表。
   * - ``board.json``、``board.md``
     - 上游板卡清单元数据。

ESP-VISION 侧
-------------

位于 ``boards/<BOARD>/``：

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - 文件
     - 用途
   * - ``boardconfig.h``
     - 引脚分配与板级运行时常量。
   * - ``imlib_config.h``
     - OpenMV ``imlib`` 功能开关。
   * - ``manifest.py``
     - 冻结的 Python 模块。
   * - ``camera.c``
     - 板级相机后端。
   * - ``display.c``
     - LCD 面板与背光实现。
   * - ``sdcard.c``
     - SD 卡供电与插卡检测实现。

公共入口 ``micropython.cmake`` 在选择源文件前会读取当前板卡可选的 ``boards/<BOARD>/board.cmake``。板目录下存在 ``camera.c``、``display.c``、``sdcard.c`` 时会自动选用相应实现。摄像头和触摸默认开启。两者都没有的板卡可参考 ``LABPLUS_Z20``，在自己的 ``board.cmake`` 中设置以下开关。

.. code-block:: cmake

   set(ESP_VISION_ENABLE_CAMERA OFF)
   set(ESP_VISION_ENABLE_LCD_TOUCH OFF)

这会移除 ``sensor`` 和 ``lcd_touch`` 模块，保留显示和屏幕抓取。USB 视频需在 ``port/mpconfigboard.h`` 中单独设置 ``#define MICROPY_HW_USB_UVC (0)`` 关闭。使用摄像头驱动的 ESP32-S3 板卡需在自己的 ``idf_component.yml`` 声明 ``espressif/esp32-camera`` 依赖，可参考 ``ESP32_S3_EYE``。

构建与烧录
----------

.. code-block:: bash

   idf.py --board <NEW_BOARD> -p /dev/ttyACM0 build flash monitor

.. note::

   本页为起步提纲。详细的适配步骤（传感器选择、PPA 配置、显示时序）将在后续补全。
