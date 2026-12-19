Ledong Max S31 教育扩展
=======================

:link_to_translation:`en:[English]`

Labplus Wiki 的“API 参考”按 MicroPython、ESP-VISION、Labplus、第三方库和教学专用库分类。通用编程使用 ``machine`` 或 ``mpython``。附带构建数据时，可在“完整固件 API 清单”核对静态成员和缺失依赖。上游文档中的接口可能随构建配置变化。

这些模块随 ``LABPLUS_LEDONG_MAX_S31`` 固件冻结。仅需导入所用模块，无需复制旧文件系统。保留 ESP-VISION 的启动和存储初始化。下例读取板载光照和气压，在 LCD 上显示读数和二维码 5 秒。

硬件上电或复位时，固件在执行用户脚本前初始化 480 × 854 屏幕并显示内置 Ledong MAX 开机图。默认尺寸的 ``display.Display()`` 复用该显示缓冲区。首次绘图或清屏会替换开机图，出厂 ``main.py`` 会自动切换至摄像头预览。无需显示时可执行 ``display.Display().deinit()`` 释放资源。MicroPython 软复位不重播开机图。显示失败不会阻止脚本或 REPL 启动。

同时使用 LVGL 和 ``audio.play()`` 时，GMF 播放任务需要在内部 RAM 中分配连续的 24 KiB 栈。板级默认配置让普通分配优先使用 PSRAM，并为必须使用内部 RAM 的任务和驱动预留 64 KiB。若创建任务失败，请检查内部 RAM 的最大连续空闲块。仅看 ``gc.mem_free()`` 无法判断栈空间是否足够。

公共协议和算法位于 ``drivers/labplus/``。各板在 ``manifest.py`` 中选用驱动，并在板级适配器中处理GPIO 范围检查和总线。可以用 ``from sht20 import SHT20`` 单独导入温湿度模块。原有的 ``from bluebit import SHT20`` 仍指向同一个类。I²C 超声波使用 ``ultrasonic.Ultrasonic``，双 GPIO 测距使用 ``hcsr04.HCSR04``。连接前确认模块型号、信号电平和供电。

扩展引脚统一使用 ``machine.Pin`` 的原生 GPIO 编号 42–47。例如 ``mpython.MPythonPin(42)`` 使用 GPIO42。旧程序需按实际接线修改，原扩展口编号 0、1、2、3、4、6 依次改为 42、43、44、45、46、47。原生 GPIO 调用保持原值。

双路输入用 ``labplus_io.DualAnalogInput(42, 43)``，返回顺序与参数一致，请核对左右或 X/Y 线序。单路模拟输入用 ``AnalogInput``，开关用 ``DigitalInput``。ADC 原始值为 0–4095，换算物理量需要标定。

使用 ``with`` 或调用 ``deinit()`` 释放资源。数字输出 ``DigitalOutput`` 必须声明有效电平，``PWMOutput`` 仅用于高电平有效的负载，要求指定频率和 0–1023 的占空比值。输出示例只定义保持关闭的函数。

.. code-block:: python

   import time
   import display
   import image
   import mpython

   lcd = display.Display()
   try:
       lux = mpython.light.read()
       hpa = mpython.barometer.read()[1] / 100
       text = "%.1f lx / %.1f hPa" % (lux, hpa)
       print(text)
       img = image.Image(lcd.width(), lcd.height(), image.RGB565)
       img.clear()
       img.draw_string_utf8(4, 4, text, color=0xffff)
       img.draw_qrcode(4, 36, text, scale=4)
       lcd.write(img, fit=False)
       time.sleep(5)
   finally:
       try:
           lcd.deinit()
       finally:
           mpython.deinit()

相机、图像与屏幕
------------------

``sensor`` 负责采集。``sensor.snapshot()`` 返回一个 ``image.Image`` 对象，示例中通常把它命名为 ``img``。无需摄像头时，可以直接创建空白图像。处理图像或运行识别算法不要求开启 LCD。

.. list-table::
   :header-rows: 1
   :widths: 25 47 28

   * - 用途
     - 数据流
     - 谁刷新 LCD
   * - 实时取景、识别框
     - ``sensor.snapshot()`` → 在 ``img`` 上绘制 → ``lcd.write(img)``
     - ``display.Display``
   * - 静态图形、中文、二维码
     - 创建 RGB565 图像 → ``img.draw_string_utf8()`` 或 ``img.draw_qrcode()`` → ``lcd.write(img)``
     - ``display.Display``
   * - 播放器、触摸按钮、菜单
     - ``lvgl_port.init()`` → 创建标签和控件 → 更新控件属性
     - LVGL
   * - 在界面中嵌入取景窗
     - ``sensor.snapshot(pixels)`` → 在同一缓冲区绘制 → ``preview.invalidate()``
     - LVGL 的 ``lv.canvas`` 控件

**普通显示**　先创建 ``lcd = display.Display()``。``lcd.write(img)`` 默认适配屏幕。保持原始尺寸时使用 ``lcd.write(img, x=x, y=y, fit=False)``。直接画到相机帧上的文字和框会修改图像像素；只想在预览区外显示结果时，可用 LVGL 标签或将图像与文字分别绘制到一张独立画布。参见 ``example/06-Peripherals/01-Display/lcd_preview.py``。

**图片与触摸**　``image.load()`` 将 PNG 或基线 JPEG 解码成 RGB565 图像。普通显示先创建 ``tp = lcd_touch.Touch()``，用 ``tp.read()`` 读取触点，用完调用 ``tp.deinit()``。触摸画线示例在 ``example/06-Peripherals/03-Touch/touch_lcd.py``。

**普通绘图**　``img.draw_qrcode(4, 36, text, scale=4)`` 在当前图像上绘制二维码，使用 ``lcd.write(img, fit=False)`` 按原尺寸显示。绘制进度条可以用两次 ``img.draw_rectangle()`` 分别画边框和填充部分。

**像素与叠图**　乐动 Max S31 固件未启用 ``framebuf``。请直接用 ``img.set_pixel()``、``img.draw_line()``、``img.draw_rectangle()`` 和 ``img.scroll()``。叠图用 ``img.draw_image()``，灰度索引可搭配 256 项 RGB565 颜色表和 256 项灰度透明度表。二值图的每行对齐到 32 位。使用依赖自定义行跨度、单色屏位序或 2 位、4 位灰度的外接屏驱动时，需要按驱动要求转换数据。

**LVGL 显示**　``lvgl_port`` 管理屏幕和触摸，``lvgl`` 管理控件和刷新。普通显示和 LVGL 不能同时控制同一块 LCD。切换前先释放当前显示对象，普通显示调用 ``lcd.deinit()``，LVGL 调用 ``lvgl_port.deinit()``。

**缓冲区**　无参数的 ``sensor.snapshot()`` 会复用采集内存。要保留旧帧，先复制或提供单独的可写缓冲区。RGB565 的 320 × 240 预览占 150 KiB，480 × 854 全屏图像占 819840 字节。``example/06-Peripherals/05-LVGL/lvgl_camera.py`` 为 QVGA 取景窗分配一次 ``bytearray``，用 ``lv.canvas.set_buffer()`` 绑定，采集后通知控件重绘。保持缓冲区引用，直至 LVGL 释放；切换分辨率时重新核对缓冲大小与行跨度。结束采集后调用 ``sensor.shutdown()``。

显示框架与源码索引
-----------------------------------------

板上只有一块 480 × 854 的 ST7102 屏幕。普通显示通过 ``display.Display.write()`` 提交图像，LVGL 通过 ``lvgl_port`` 获取同一块面板并按需重绘控件。两条路径共用屏幕、背光和 ST7123 触摸硬件。``img.flush()`` 将图像发送给电脑预览，不会刷新板载屏。

下表的 ``<board>`` 代表 ``boards/LABPLUS_LEDONG_MAX_S31``。

.. list-table::
   :header-rows: 1
   :widths: 20 35 45

   * - 功能
     - 接口或职责
     - 项目文件
   * - 摄像头
     - ``sensor.snapshot()``
     - ``modules/py_sensor.c``、``platform/camera_framebuffer.c``、``<board>/camera.c``
   * - 图片解码
     - ``image.load()`` 返回 RGB565 图像
     - ``<board>/_image_codec.py``、``modules/py_image.c``
   * - 图像处理
     - ``image.Image``、绘图、中文和二维码
     - ``modules/py_image.c``、``platform/esp_vision_shapes.c``、``components/imlib/``
   * - 普通显示
     - ``display.Display``、背光、释放屏幕
     - ``modules/py_display.c``、``platform/display.c``
   * - 触摸
     - ``lcd_touch.Touch`` 或 LVGL 输入回调
     - ``modules/py_lcd_touch.c``、``platform/lcd_touch.c``
   * - 控件界面
     - ``lvgl`` 控件、``lvgl_port`` 初始化与释放
     - ``modules/py_lvgl_port.c``、``cmake/lvgl_bindings.cmake``、``lib/lv_binding_micropython/``
   * - 面板配置
     - RGB 时序、触摸、背光、屏幕初始化命令
     - ``<board>/bmgr/board_devices.yaml``、``<board>/bmgr/board_peripherals.yaml``、``<board>/bmgr/st7102_init_cmds.h``
   * - 内置资源
     - 开机图和共享中文字体
     - ``assets/ledong_boot.jpg``、``<board>/ledong_boot.S.in``、``assets/heiti_22.c``、``tools/prepare_heiti_font.py``
   * - 固件配置
     - 模块开关、冻结库和构建入口
     - ``<board>/port/mpconfigboard.h``、``<board>/port/mpconfigboard.cmake``、``<board>/manifest.py``、``micropython.cmake``
   * - 电脑预览
     - ``img.flush()``
     - ``modules/py_image.c``、``platform/preview.c``

引脚和资源
----------

仅在课程或教学平台明确要求 EduCore 时使用 ``educore``。常规示例使用 MicroPython 和 ``mpython``。在该教学环境中，``educore.pin`` 使用 GPIO42–47。GPIO61 为按键 A，GPIO24/25 对应 I²C0 的 SCL/SDA。模拟输入沿用板载 0–2 V 校准。使用 ``button().status()``、``accelerometer().X()`` （g）和 ``compass().direction()`` 读取板载器件。外接声音传感器和 PWM 扬声器需指定引脚。结束时对引脚、舵机和扬声器调用 ``deinit()``。

使用 ``display.Display()``、``audio`` 和 ``mpython.rfid``。未提供 ``button_b``、``music``、``lcd`` 或 ``rfid.rfid_522`` 别名。串口由调用者配置波特率、超时并释放。外设驱动需按具体模块、供电和固件版本验证。

每次重新打开 mPython 驱动时，IMU 首次读取前等待 50 ms，气压计初始化时等待 260 ms。后续读取复用当前实例。RC522 初始化或 FIFO 自检失败会抛出 ``OSError``，只有读卡器正常且未检测到卡片时才返回 ``None``。初始化失败时请核对读卡器型号、地址和复位状态。

兼容范围与来源
--------------

参考 labplus-cn/labplus_mpython_esp32s3 的 ``feature/gmf`` （``a88e7ad0``）。表中省略文件后缀 ``.py``。同名文件优先核对 L 版本。

* B = ``port/boards/labplus_Ledong_v2/modules``
* M = ``port/modules``
* C = ``port/file_system/common``
* L = ``port/file_system/labplus_Ledong_v2``
* V = ``port/boards/labplus_for_xuejing/modules/v831``

许可证列仅列出对应源文件的明确声明。问号表示未见文件级声明，未复制这些实现。星号指两份蓝牙目录中的 MIT 声明，不包括 ``application/beacon.py``、``ble_advertising.py``、``ble_esp32s3.py`` 和目录外的文件。

.. list-table::
   :header-rows: 1
   :widths: 27 13 60

   * - 源文件
     - 许可证
     - S31 接口和限制
   * - ``B/mpython``, ``B/servo``, ``C/Servo``, ``B/educore/_educore``
     - B/mpython, B/servo: MIT
     - 复用板载驱动。``mpython.i2c`` 可直接访问方法，也可调用。提供 ``numberMap``、PWM ``servo.Servo`` 和下述 ``educore`` 子集。引脚使用原生 GPIO 编号。
   * - ``mpython_i18n``
     - —
     - 此分支没有该模块。独立实现的 ``localized_text(zh, en)`` 和 ``print_i18n`` 读取可选的 ``firmware_language.IS_ENGLISH``，默认中文。
   * - ``M/bluebit``, ``M/_dht``, ``M/neopixel``
     - MIT
     - 支持 I²C SHT20、AmbientLight、Ultrasonic、DelveBit 和 RFID 扫描，以及气体、红外避障、水位和土壤湿度模拟阈值。DHT11、NeoPixel 和 DS18B20 使用 micropython-lib。
   * - ``M/hcsr04``
     - Apache-2.0
     - ``HCSR04`` 接受原始 GPIO。``educore.ultrasonic(trig=42, echo=43)`` 使用原生 GPIO 编号。省略两者时使用 Bluebit I²C 测距。
   * - ``M/apds9960``, ``M/paj7620``
     - ?
     - ``Gesture`` 提供 RGBC、接近和手势 FIFO 解码。``PAJ7620`` 需要已初始化的模块或通过 ``profile`` 传入厂商寄存器序列。
   * - ``M/max30102``, ``M/hrcalc``
     - ?
     - 调用 ``MAX30102.setup()`` 后用 ``read_sequential()`` 读取红光和红外数组，结束时调用 ``shutdown()``。``calc_hr_and_spo2(ir, red)`` 接受 25 Hz 的 25–1024 对样本。仅供教学估算，需检查两项有效标志。
   * - ``M/ATGM336H_5N``, ``M/weather``
     - ?
     - ``GPS(uart)`` 和 ``BDS`` 依次调用 ``GNSS_Read()`` 和 ``GNSS_Parese()`` 解析 RMC，成功后再取坐标。``WEATHER(uart)`` 校验 Modbus CRC，读取雨量、风和环境寄存器。
   * - ``M/pm25``, ``M/solar``, ``M/forece``
     - ?
     - ``PM25`` 需要校准模拟分压、基线并指定 LED 引脚。``SolarPanel`` 使用 I²C 0x12 读取光照和控制舵机。0x50 的 ``Forece`` 返回牛顿和克。``educore.force`` 使用 0x6f 的 DelveBit。
   * - ``M/mddrv8837``, ``M/ir_remote``, ``M/mfrc``
     - ?
     - 电机命令前先调用 ``MDDRV8837(i2c).begin()``。``IRReceiver(gpio).scan()`` 轮询标准 NEC。``Rfid().get_serial_num()`` 通过板载读卡器返回小端 UID 的十进制字符串或 ``None``。钱包操作使用原生 ``rfid``。
   * - ``M/xgo``, ``M/helloFly``
     - ?
     - ``XGO(uart)`` 仅读取电量和固件。``helloFly.pyLink_pack`` 和 ``unpack`` 仅处理 PyLink 帧。
   * - ``M/font/``
     - ?
     - 使用 ``img.draw_string_utf8()`` 或 LVGL 的共享中文字体。未打包旧位图字体。
   * - ``M/umqtt/simple``, ``M/umqtt/robust``, ``M/siot``
     - M/siot: MIT
     - 使用锁定版本的 micropython-lib 客户端。``siot.iot`` 为精确主题增加 QoS 0/1 回调。``educore.mqttclient`` 缓存文本消息。
   * - ``M/tinywebio``, ``L/tinywebio``
     - Unlicense
     - ``Server.route(path)`` 注册精确匹配的 GET 处理函数。``start()`` 默认绑定 127.0.0.1:8888。每次 ``poll()`` 阻塞等待一个连接，头部上限 2048 字节。退出时调用 ``stop()``。
   * - ``smart_home_mqtt``, ``smart_home_rules``, ``Aqara``
     - —
     - 此分支无对应文件。独立实现的 ``SmartHomeMQTT`` 在 ``sh/v1/<key>`` 发布注册、状态和事件。仅执行已注册的本地动作，未接入远程控制或 Aqara 网关。
   * - ``M/mpython_ble/``, ``B/educore/mpython_ble/``, ``B/educore/_ble``, ``M/espnow``, ``M/radio``
     - MIT\*
     - 板级配置关闭 BLE 和 ESP-NOW。相关封装需要原生协议栈、摄像与音频并用时的剩余堆空间和兼容对端。仅有 Wi-Fi 无法提供这些接口。
   * - ``C/lib/k210_ai/``, ``C/lib/k230_ai/``, ``B/educore/k230_ai/``, ``C/smartcamera_new``, ``C/smartcamera_k230``, ``B/educore/_smartcamera``, ``B/educore/_camera1956``, ``V/``
     - ?
     - ``camera_uart.CameraUART(uart, model)`` 支持 K210、K230、V831 的定长二进制帧（类型 1）。``send(cmd, subtype, data)`` 接受最多 8 字节。``receive()`` 返回元组，数据不完整时返回 ``None``，校验失败抛出 ``ValueError``。不提供字符串协议、模型管理或 S31 本地推理。
   * - ``M/ai_cloud``, ``M/xunfei``, ``L/xunfei_llm_api``
     - ?
     - 未打包云客户端。百度接口通过 HTTPS 使用 OAuth，讯飞使用签名 WSS，LLM 示例指向测试 HTTPS 服务。应使用可信中继、证书校验、同步时钟和短期凭据。上传音频或图像前应取得同意。

网络和本地规则
--------------

使用 ``network.WLAN(network.STA_IF)`` 以站点模式联网，调用 ``sta.connect(ssid, password)`` 发起连接，再等待 ``sta.isconnected()`` 并设置超时。热点模式使用 ``network.WLAN(network.AP_IF)``。需要校时时，联网后单独调用 ``ntptime.settime()``。

先连接 Wi-Fi，再显式传入代理地址、端口和凭据。默认 MQTT 连接为明文。传输敏感数据时使用校验证书的 TLS 上下文和对应端口。凭据仅在运行时提供，不写入示例、固件或日志。定期调用 ``siot.MqttClient`` 实例的 ``mqtt_check_msg()``，退出前调用 ``disconnect()``。HTTP 路由没有身份验证，应保留回环地址。

规则无需网络。主循环调用 ``tick()``。条件持续满足去抖时间后触发一次，恢复为假后才能再次触发，并受冷却时间限制。

.. code-block:: python

   import time
   import mpython
   from smart_home_rules import SmartHomeRules

   rules = SmartHomeRules()
   rules.add_event('press', mpython.button_a.status, '==', 1,
                   lambda: print('A'), debounce_ms=40, cooldown_ms=250)
   while True:
       rules.tick()
       time.sleep_ms(10)
