乐动掌控Max 教育扩展
=======================

:link_to_translation:`en:[English]`

Labplus Wiki 的“API 参考”按 MicroPython、ESP-VISION、Labplus、第三方库和教学专用库分类。通用编程使用 ``machine`` 或 ``mpython``。附带构建数据时，可在“完整固件 API 清单”核对静态成员和缺失依赖。上游文档中的接口可能随构建配置变化。

在 Labplus 知识库中选择板型、固件版本和配置。手册、Wiki 和 AI 使用相同的实验编号。乐动掌控Max 可通过 ``bluetooth.BLE`` 使用低功耗蓝牙，通过 ``espnow.ESPNow`` 在同信道设备间传输数据。旧固件请先核对 ``network.ble`` 和 ``network.espnow``。运行前需另行确认外接设备、接线和文件。

板级 ``manifest.py`` 从 ``modules/labplus/`` 按文件选择公共模块及其依赖。各板可以选择不同的组合，用户仍然直接导入模块名。板载传感器的校准和单位换算统一在 ``mpython`` 中。

这些模块随 ``LABPLUS_LEDONG_MAX_S31`` 固件冻结。仅需导入所用模块，无需复制旧文件系统。保留 ESP-VISION 的启动和存储初始化。光照和气压实验使用板载传感器，显示二维码时还需要 LCD。

硬件上电或复位时，固件在执行用户脚本前初始化 480 × 854 屏幕并显示内置乐动掌控Max 开机图。默认尺寸的 ``display.Display()`` 复用该显示缓冲区。首次绘图或清屏会替换开机图，出厂 ``main.py`` 会自动切换至摄像头预览。无需显示时可执行 ``display.Display().deinit()`` 释放资源。MicroPython 软复位不重播开机图。显示失败不会阻止脚本或 REPL 启动。

同时使用 LVGL 和 ``audio.play()`` 时，GMF 播放任务需要在内部 RAM 中分配连续的 24 KiB 栈。板级默认配置让普通分配优先使用 PSRAM，并为必须使用内部 RAM 的任务和驱动预留 64 KiB。若创建任务失败，请检查内部 RAM 的最大连续空闲块。仅看 ``gc.mem_free()`` 无法判断栈空间是否足够。

各板在 ``manifest.py`` 中从 ``modules/labplus/`` 选用公共驱动。连接外接 I²C 模块时，先从主控获取共享总线实例，再分别传给各驱动。接线前确认模块型号、信号电平和供电。

.. code-block:: python

   import mpython
   from sht20 import SHT20
   from ultrasonic import Ultrasonic

   bus = mpython.i2c()
   climate = SHT20(bus)
   distance = Ultrasonic(bus)

从 ``bluebit`` 导入的仍是同一个类，也需要传入总线。原有的 ``SHT20()`` 改为 ``SHT20(bus)``。DelveBit 的地址参数仍在前面，例如 ``DelveBit(0x6f, bus)``。双 GPIO 测距使用 ``hcsr04.HCSR04``。

乐动掌控Max 的 I²C0 三个插座共用 GPIO24（SCL）和 GPIO25（SDA）。两个 SHT20 的地址都是 0x40，第二个可改接 I²C1。下面选用空闲的 GPIO42（SCL）和 GPIO43（SDA）。GPIO 扩展口与 I²C0 插座线序不同，断电后按信号逐线连接，并核对电源、地、电平和上拉。

.. code-block:: python

   import machine
   import mpython
   from sht20 import SHT20

   bus0 = mpython.i2c()
   bus1 = machine.I2C(1, scl=machine.Pin(42), sda=machine.Pin(43), freq=100000)
   first = SHT20(bus0)
   second = SHT20(bus1)
   print(first.temperature(), second.temperature())

也可改用 GPIO44/45 或 GPIO46/47，按 SCL、SDA 顺序替换。I²C1 同时只能选一组，其他地址的模块可复用同一总线实例。换板后请查询该板的控制器和可用引脚。

如果前两个传感器按上例接线，还可在空闲的 GPIO44/45 上用软件 I²C 连接第三个同地址传感器。软件总线不占硬件控制器，需要独立的开漏引脚和合适的上拉。实际速率受软件时序影响。

.. code-block:: python

   soft = machine.SoftI2C(scl=machine.Pin(44), sda=machine.Pin(45), freq=100000)
   third = SHT20(soft)
   print(third.temperature())

把丝印和原生编号分开处理。乐动掌控Max 上 ``P0`` 查表得到 GPIO42，``42``、``IO42`` 和 ``GPIO42`` 都直接传整数 42。裸数字 0 始终表示 GPIO0。更换板型后请重新查表。未登记的丝印、按键和板载总线不能分配给外设。

简单数字输入输出、ADC、PWM 直接使用 ``machine.Pin``、``machine.ADC``、``machine.PWM``。先核实有效电平，以关闭状态初始化输出。用完 PWM 后调用 ``deinit()``。需要阈值判断、单位换算或通信协议时再使用公共驱动。水位和气体驱动使用 0–4095 的阈值，实际触发点需要标定。

下面以接在 P0 的水位模块为例。

.. code-block:: python

   from mpython import PIN_MAP
   from water_level import WaterLevelSensor

   sensor = WaterLevelSensor(PIN_MAP["P0"])
   try:
       print(sensor.get_raw_val(), sensor.detect())
   finally:
       sensor.deinit()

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

**像素与叠图**　乐动掌控Max 固件未启用 ``framebuf``。请直接用 ``img.set_pixel()``、``img.draw_line()``、``img.draw_rectangle()`` 和 ``img.scroll()``。叠图用 ``img.draw_image()``，灰度索引可搭配 256 项 RGB565 颜色表和 256 项灰度透明度表。二值图的每行对齐到 32 位。使用依赖自定义行跨度、单色屏位序或 2 位、4 位灰度的外接屏驱动时，需要按驱动要求转换数据。

**LVGL 显示**　``lvgl_port`` 管理屏幕和触摸，``lvgl`` 管理控件和刷新。普通显示和 LVGL 不能同时控制同一块 LCD。切换前先释放当前显示对象，普通显示调用 ``lcd.deinit()``，LVGL 调用 ``lvgl_port.deinit()``。

**缓冲区**　无参数的 ``sensor.snapshot()`` 会复用采集内存。要保留旧帧，先复制或提供单独的可写缓冲区。RGB565 的 320 × 240 预览占 150 KiB，480 × 854 全屏图像占 819840 字节。``example/06-Peripherals/05-LVGL/lvgl_camera.py`` 为 QVGA 取景窗分配一次 ``bytearray``，用 ``lv.canvas.set_buffer()`` 绑定，采集后通知控件重绘。保持缓冲区引用，直至 LVGL 释放；切换分辨率时重新核对缓冲大小与行跨度。结束采集后调用 ``sensor.shutdown()``。

**复用 GC0328 驱动。** 在目标板的 ``board.cmake`` 中设置 ``set(ESP_VISION_ENABLE_GC0328 ON)``，即可编译 ``platform/sensors/gc0328/gc0328.c``。驱动向 ``esp_cam_sensor`` 注册 DVP 探测器，SCCB 地址为 ``0x21``，PID 为 ``0x9d``，提供 320 × 240 YUYV 格式。DVP 引脚、SCCB 总线、时钟及复位接线由板级配置负责。采集后端需包含 ``sensors/gc0328/gc0328.h``，接受 ``ESP_VISION_GC0328_PID`` 和 ``esp_vision_gc0328_format`` 中的尺寸。乐动掌控Max 使用外部晶振，其他板复用寄存器表前需核对时序。

显示框架与源码索引
-----------------------------------------

板上只有一块 480 × 854 的 ST7102 屏幕。普通显示通过 ``display.Display.write()`` 提交图像，LVGL 通过 ``lvgl_port`` 获取同一块面板并按需重绘控件。两条路径共用屏幕、背光和 ST7123 触摸硬件。``img.flush()`` 将图像发送给电脑预览，不会刷新板载屏。

启用 PNG 和基线 JPEG 加载时，在板级配置中启用 ``ESP_VISION_HAS_IMAGE_CODEC``，并在板级 manifest 中冻结 ``modules/_image_codec.py``。用户统一调用 ``image.load()``。解码时根据 ``ESP_VISION_LCD_WIDTH`` 和 ``ESP_VISION_LCD_HEIGHT`` 限制图片最长边和总像素数，支持横竖两个方向。

下表的 ``<board>`` 代表 ``boards/LABPLUS_LEDONG_MAX_S31``。

.. list-table::
   :header-rows: 1
   :widths: 20 35 45

   * - 功能
     - 接口或职责
     - 项目文件
   * - 摄像头
     - ``sensor.snapshot()``
     - ``modules/py_sensor.c``、``platform/camera_framebuffer.c``、``platform/sensors/gc0328/``、``<board>/camera.c``
   * - 图片解码
     - ``image.load()`` 返回 RGB565 图像
     - ``modules/_image_codec.py``、``modules/py_image.c``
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

外接 MFRC522 可用上文配置的硬件 I²C1，调用 ``reader = rfid.Reader(bus1, address=0x2f)``，再调用 ``reader.uid()``。板载和外接实例可分别读取。对同一硬件总线和地址的多次打开会共用扫描任务。逐个调用 ``deinit()`` 释放引用。最后一个实例关闭前不能重配该总线。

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
     - 电机命令前先调用 ``MDDRV8837(i2c).begin()``。``IRReceiver(gpio).scan()`` 轮询标准 NEC。``Rfid().get_serial_num()`` 使用板载读卡器，``Rfid(bus).get_serial_num()`` 使用外接读卡器，均返回小端 UID 的十进制字符串或 ``None``。钱包操作使用原生 ``rfid``。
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
     - 启用这两项功能的固件直接使用 MicroPython 的 BLE 和 ESP-NOW 接口。固件未包含旧版封装。 使用 ESP-NOW 默认速率。ESP-IDF 6 按对端配置速率，本固件不支持全局设置 ``config(rate=...)``。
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

micro:bit / Z20 双电机拓展板
----------------------------

Z20 固件的 ``microbit_shield`` 模块控制外接 STM8S003 的 M1、M2。使用金手指 P19（SCL，GPIO43）和 P20（SDA，GPIO44）对应的共享 I²C0，7 位地址为 ``0x11``。此地址不能与同一总线的其他设备冲突。拓展板没有电池检测、关机或测速接口。

``from microbit_shield import M1, M2, motor`` 后，``motor.set_speed(M1, 40)`` 设置 M1。速度范围为整数 -100 至 100，负值反转，0 停止。换向前先用 ``motor.stop(M1)`` 停稳。在 ``finally`` 中使用 ``motor.stop()`` 停止两路。``microbit_shield.deinit()`` 只停止本模块启动的通道，保留总线。软复位会尝试停机，掉电或总线故障时不能保证送达。先架空车轮，再运行 ``example/labplus/robot/microbit_shield_motors.py``。

HY2.0 四针母座和舵机三针排针仅转接金手指信号。Z20 按 ``mpython.PIN_MAP`` 将丝印转换一次，使用 ``machine.Pin``、``machine.ADC``、``machine.PWM`` 或现有舵机驱动。micro:bit 使用自身的引脚对象，电机驱动单文件可通过 ``microbit.i2c.write`` 发送相同命令。

Z20 舵机与蜂鸣器
----------------

优先使用 ``servo.Servo`` 控制舵机。先停止已有的蜂鸣器 PWM。Z20 在创建舵机 PWM 前将 ``mpython.BUZZER_PIN``（GPIO21）设为低电平输出，减少喇叭噪声。舵机运行期间不要重新启用蜂鸣器。旧版固件可参考 ``example/labplus/z20/servo_center.py`` 显式拉低 GPIO21。示例使用 P0（GPIO1），请按舵机规格核对供电和脉宽。在 ``finally`` 中调用 ``deinit()`` 释放舵机 PWM。

LabPlus R1 编程小车
-------------------

Z20 固件内置区分大小写的 ``labplus_R1``。micro:bit 使用 MicroPython 时将 ``modules/labplus/labplus_R1.py`` 放入设备文件系统，按需加入 ``hcsr04.py`` 和 ``ir_remote.py``。测距与红外需要固件支持 ``machine.time_pulse_us`` 和微秒计时。请根据实际固件检查可用内存和模块。断电插拔，按 `R1 产品资料 <https://wiki.labplus.cn/src/products/labplus-r1/resources.html>`_ 核对供电、开关和接线。

``Robot()`` 在 P19/P20 的共享 I²C 上读取 CH582M（7 位地址 ``0x12``），要求 ID 为 ``0x5A``、协议为 ``0x14``。首次使用运行 ``example/labplus/robot/labplus_r1_sensors.py``，只读取传感器。五路循迹从左至右，数字位图最低位对应最左侧。需要补光时打开 ``line_led(True)``，等至少一个 10 ms 采样周期再读取。

架空车轮后可试双轮。单独控制时 ``motor(0, speed)`` 为左轮，1 为右轮，速度范围为 −100 至 100。停车会退出 PID。Z20 软复位时会尝试停止本模块启动的电机。主控断电或总线故障时无法保证停车。

.. code-block:: python

    from labplus_R1 import Robot
    from time import sleep

    car = Robot()
    try:
        car.drive(25, 25)
        sleep(1)
    finally:
        car.stop()

* 从控接口包括 ``servo(0, 90)``（通道 0/1，传入 None 关闭输出）、``rgb(1, 4)``（前灯红、蓝）、``light()``、``line()``、``line_dig()`` 和 ``pid_start()``。开启 PID 会驱动车轮。按键自动校准会旋转车身，``factory_reset()`` 会清除循迹校准记录。
* 主控直连的 ``bottom(None, 8, 0, 0)`` 将四颗 P15 底灯设为暗红色，单灯编号 0 至 3。``beep()`` 需要接通 P0 蜂鸣器开关。``ir_button()`` 轮询 P16 NEC 按键，无帧返回 None。外接超声波使用 ``distance_cm()``，P14 触发、P13 回波，超时抛出 OSError。5 V 回波需先转换为 3.3 V。

R1 遥控器可使用 NEC 扩展地址。仪表盘在 P16 使用 ``IRReceiver(PIN_MAP["P16"], extended=True)``，先调用 ``start_capture()`` 缓冲下降沿，定期调用 ``scan()`` 并在退出时调用 ``deinit()``。命令反码仍需匹配。不要同时用另一个接收器读取 P16。

17 键遥控器的地址是 ``0xBF00``。Z20 使用 ``r1_remote.Remote`` 获取键名。数字键返回字符串，星号和井号返回 ``"*"`` 和 ``"#"``，上、左、确认、右、下分别返回 ``UP``、``LEFT``、``OK``、``RIGHT``、``DOWN``。无按键时返回 None。默认忽略重复帧，``read(True)`` 接受长按重复帧。按键 1 的编码为 0。独立部署时需要同时提供新版 ``ir_remote.py`` 和 ``r1_remote.py``。

.. code-block:: python

    import time
    from r1_remote import Remote, key_code

    remote = Remote()
    try:
        while True:
            key = remote.read()
            if key is not None:
                print(key, hex(key_code(key)))
            time.sleep_ms(10)
    finally:
        remote.deinit()

Z20 新版固件在 P16 的 GPIO 中断里记录下降沿时间，最多缓存 256 个边沿。启动接收后，主循环先读按键，再处理一次测距或刷屏，避免长时间休眠。缓存满后会丢弃最早的边沿并重新寻找引导码。显示最后一个键名和累计次数可以区分连续按下同一键。切换灯光等操作使用默认的单次按键，持续控制可用 ``read(True)``，并在超时未收到有效帧时停车。
