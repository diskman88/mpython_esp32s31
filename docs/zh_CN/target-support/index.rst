芯片与开发板支持
================

:link_to_translation:`en:[English]`

ESP-VISION 文档按支持的芯片分别构建。请选择开发板固件所使用的芯片，使文档中的模块和 API 与默认固件保持一致。

支持的开发板
------------

.. note::

   当前标准 ESP32-P4 预编译固件支持芯片版本 v3.1–v3.99。这里指 esptool 报告的芯片版本，不是开发板或模组丝印版本。烧录前须核对所选镜像的实际版本范围；仅凭板名或笼统的 v3.x 标记不足以确认兼容。

   此处不提供 ESP32-P4 v1.3 的预编译固件。有需要的用户须自行编译并验证：选择对应板型，在 menuconfig 中启用 ``CONFIG_ESP32P4_SELECTS_REV_LESS_V3``，选择与实际芯片兼容的最低版本，并重新编译 bootloader 和应用。IDF 的 v3 之前版本与 v3.x 目标互不兼容，不能强刷 v3.x 镜像或修改镜像版本头绕过检查。

.. include:: _generated/boards.rst

芯片能力与板级能力
------------------

所选芯片控制芯片级源文件选择。例如，只有 ``IDF_TARGET`` 为 ``esp32p4`` 时， ``micropython.cmake`` 才会加入 ``h264`` 和 ``rtsp``。板级配置还可以通过 ``boards/<BOARD>/board.cmake`` 进一步启用或关闭 ZXing-C++ 条形码后端等功能。

API 导航和芯片相关的符号条件会根据这些构建文件生成。因此， ``micropython.cmake``、 ``boards/*/port/mpconfigboard.cmake`` 和各开发板的 ``board.cmake`` 是 ESP-VISION API 可用性的权威来源。

标准 MicroPython 功能
---------------------

标准 MicroPython 功能采用另一条配置路径：全局 ``overlay/micropython/ports/esp32/mpconfigport.h`` 与各开发板的 ``mpconfigboard.h``。上表会索引这些文件中显式启用的基础能力，其他条件还可能取决于芯片能力和固件配置。

当前开发板头文件也都关闭了 Bluetooth 和 ESP-NOW；S31 开发板还关闭了 ``machine.ADC`` 和 ``machine.ADCBlock``。开发板仍需具备相应网络硬件和固件配置， ``network.WLAN`` 才能建立连接。

这些条件并非只由芯片决定，因此芯片选择器会过滤 ESP-VISION API 参考，但不代表标准 MicroPython 模块的完整清单。构建环境兼容性说明统一维护在项目 README 中。

芯片文档描述当前开发板配置共同采用的默认能力。自定义开发板或修改编译选项后的固件可能与已发布芯片页面不同；发生差异时应以固件配置为准。

Ledong Max S31 LCD
------------------

2.95 英寸 ST7102 屏幕的分辨率为 480 × 854，ESP32-S31 以 30 MHz 输出 16 位 RGB565，屏端使用 RGB666 输入模式。1071 行的垂直周期需要 ESP-IDF PARLIO VSYNC 补丁。RGB 数据 GPIO 映射需与实际接线一致。

Ledong Max S31 共享 I²C
------------------------

``machine.I2C(0, freq=100000)`` 复用 Board Manager 管理的硬件 I²C0（SCL GPIO24、SDA GPIO25），与板载驱动共享，不会直接重新初始化或删除控制器。首次构造为当前 VM 的 Python 设备选择频率；后续构造复用句柄，拒绝不同频率或引脚配置。软复位释放 Python 自己的设备和 Board Manager 引用，物理总线生命周期由 Board Manager 控制。禁止将 I²C0 用作从设备或把其引脚分配给其他硬件 I²C 控制器；本板的硬件 I²C 实现不支持 ``stop=False``。板级总线使用期间不要通过 ``SoftI2C`` 或其他方式独立配置这些引脚。

.. code-block:: python

   from machine import I2C

   i2c = I2C(0, freq=100000)
   print([hex(address) for address in i2c.scan()])

Ledong Max S31 RFID
-------------------

``LABPLUS_LEDONG_MAX_S31`` 提供板级 ``rfid`` 模块，适用于 7 位 I²C 地址为 ``0x2f`` 的 MFRC522。它与其他板载设备共享 Board Manager 硬件 I²C 总线（SCL GPIO24、SDA GPIO25）。驱动使用软件复位，读卡器的硬件复位引脚须保持非复位状态。``rfid.uid()`` 返回当前卡片 UID 的 bytes，未检测到卡片时返回 ``None``。钱包接口只访问指定的卡片数据块。

.. code-block:: python

   import rfid
   import time

   rfid.init()
   try:
       while True:
           uid = rfid.uid()
           if uid is not None:
               print("UID:", uid.hex())
           time.sleep_ms(200)
   finally:
       rfid.deinit()

离线 RFID 钱包
~~~~~~~~~~~~~~~

使用 MIFARE Classic 1K 或 4K 卡上专用的全零数据块。钱包支持第 4–62 块中的数据块，不占用扇区尾块。调用时传入当前卡片 UID、数据块号和扇区的 6 字节密钥。多台读卡器须使用同一块号和对应密钥。末尾可选参数为真时使用 Key B，默认使用 Key A。

使用 ``rfid.wallet_open(uid, block, key, initial_balance)`` 初始化专用块，再用 ``rfid.wallet_balance(uid, block, key)`` 查询余额、``rfid.wallet_recharge(uid, block, key, amount)`` 充值、``rfid.wallet_debit(uid, block, key, amount)`` 扣款。接口均返回整数余额，范围为 0 至 2147483647。充值与扣款金额必须为正整数。余额不足时扣款抛出 ``ValueError``。

固件自带交互示例。在 MicroPython REPL 中传入专用测试卡的扇区密钥。下例使用测试卡的出厂默认密钥。选择查余额、开户、充值或扣款后，按提示贴卡。输入 ``q`` 或按 Ctrl+C 退出。

.. code-block:: python

   import rfid_wallet_demo
   rfid_wallet_demo.run(bytes.fromhex("FFFFFFFFFFFF"), block=4)

写入通过扇区认证，然后读取整个值块校验。移卡或通信中断导致写入结果无法验证时，应先重新读取余额，再决定是否重试。卡内只保存余额。本接口没有交易流水、防重放或损坏值块恢复能力。离线积分原型应使用独立测试卡和由应用管理的密钥。

Ledong Max S31 音频
-------------------

板级 ``audio`` 模块通过 ES8389 编解码驱动控制 ES8390。调用 ``audio.init('play')`` 或 ``audio.init('record')``，然后使用 ``audio.write(buffer)`` 播放或 ``audio.readinto(buffer)`` 录音。数据格式为 16 kHz、双声道交错、有符号 16 位小端 PCM；缓冲区长度必须是四字节帧的整数倍。播放音量使用 ``audio.volume(0..100)`` 设置。切换模式前调用 ``audio.deinit()``；软复位时也会释放音频资源。麦克风 PGA 配置为 36.5 dB。

``audio.record(file_name, record_time=5, bits_per_sample=16, channels=1, sampleRate=16000)`` 按文件扩展名录制 WAV 或 Ogg/Opus，并覆盖同名文件。录音支持 16 kHz、16 位、单声道或双声道采样。Opus 最后不足一包时会补静音；录音失败可能留下不完整文件。``audio.recorder_init()`` 和 ``audio.recorder_deinit()`` 可在多次录音之间保持设备打开。

统一录音示例位于 ``example/06-Peripherals/09-Audio/record.py``，修改文件名后缀即可选择 ``.wav``、``.ogg`` 或 ``.opus``。内部 ``_audio_codec`` 模块提供 Opus 编码器和 Ogg 封装器，应用代码无需导入。

调用 ``audio.player_init()`` 后，``audio.play(source)`` 使用 GMF 在后台播放本地路径、文件 URI 或 HTTP(S) URL，支持 PCM WAV、MP3 解码和 Ogg/Opus。Ogg/Opus 源可使用 ``.ogg`` 或 ``.opus`` 扩展名，也支持带查询参数或片段的 URL。使用 ``pause()``、``resume()``、``stop()`` 和 ``player_status()`` 控制播放。HTTPS 需要有效的服务器证书和正确的设备时间。播放期间独占音频设备；本地播放持有存储 I/O 屏障，将存储交给主机写入前应先结束播放。本地播放示例位于 ``example/06-Peripherals/09-Audio/play.py``，同目录的 ``network_play.py`` 展示 Wi-Fi 连接和网络播放。

Ledong Max S31 的 16 MiB Flash 中，应用从 ``0x10000`` 开始，大小为 ``0x87D000``。FAT 从 ``0x88D000`` 开始，大小为 ``0x773000``。语音和视觉模型共享文件系统，固件不预装模型。

.. warning::

   新布局移动了 FAT 起点。先备份文件，再用匹配的完整 ``flash`` 更新引导程序、分区表和应用。仅烧录应用无法迁移布局。初始化会丢失原数据，须先获得授权。参见 :doc:`../storage/index`。不要再按旧偏移写入模型。

将 ``ESP_SR_DIR`` 指向 ESP-SR 2.6.0 组件，``PORT`` 指向 USB OTG 串口。按需执行以下命令。识别使用 ``srmodels.bin``，合成使用 ``esp_tts_voice_data_xiaole.dat``。带语音应答的识别需要两者。打包工具要求输出文件尚不存在。

.. code-block:: sh

   esp-vision-device files mkdir /flash/models --recursive --port "$PORT"
   python tools/audio/pack_sr_models.py "$ESP_SR_DIR" "$ESP_VISION_WORK_DIR/srmodels.bin"
   esp-vision-device files write /flash/models/srmodels.bin --file "$ESP_VISION_WORK_DIR/srmodels.bin" --port "$PORT"
   esp-vision-device files write /flash/models/esp_tts_voice_data_xiaole.dat --file "$ESP_SR_DIR/esp-tts/esp_tts_chinese/esp_tts_voice_data_xiaole.dat" --port "$PORT"

初始化时从文件加载到 PSRAM 并校验长度和 SHA-256。文件缺失或无效时抛出 ``OSError``，内存不足时抛出 ``MemoryError``。识别数据占 2,972,489 字节，另需工作区，调用 ``audio.sr.deinit()`` 可释放。离线中文合成调用 ``audio.tts.model_init()`` 后使用 ``audio.tts.generate(text)`` 在后台合成，期间独占音频设备。合成数据占 2,938,039 字节，软复位或初始化识别时释放。若配置唤醒应答，初始化时先合成一次，识别期间只保留应答音频。识别结束后再次合成会重新加载文件。替换已缓存的语音文件后请软复位。

离线唤醒和中文命令词识别通过 ``audio.sr.init(wakeup_word=None, timeout=6000)`` 启动，唤醒词为“Hi ESP”；可选的中文 ``wakeup_word`` 是唤醒后的应答语句，需要安装上述语音数据。使用 ``sr.add(id, text)`` 添加拼音命令词，并通过 ``sr.update()`` 生效；``sr.get_latest_id()`` 返回并清除最近的命令编号，``sr.set_callback(id, callback)`` 注册回调。``sr.trigger_wakeup()`` 可跳过唤醒词直接进入监听，``sr.deinit()`` 释放麦克风。识别期间占用音频设备；启用语音应答时保持麦克风和扬声器通道打开，应答结束后开始检测命令词。

Ledong Max S31 六轴和气压计
---------------------------

板级 ``imu`` 和 ``barometer`` 模块使用共享硬件 I²C 总线。``imu.init()`` 默认地址为 ``0x6b``，``barometer.init()`` 默认为 ``0x76``；如需使用芯片支持的另一个 7 位地址，可传入位置参数。``imu.read()`` 返回 ``(ax, ay, az, gx, gy, gz, temperature)``，单位分别为 m/s²、度/秒和 °C，坐标轴不做重映射。``barometer.read()`` 返回 ``(temperature, pressure)``，单位为 °C 和 Pa。两个模块均提供 ``deinit()``；软复位时也会释放各自的总线引用。

Ledong Max S31 mpython 外设入口
--------------------------------

Ledong Max S31 没有板载 SD 卡，固件关闭 SD 卡初始化；文件可保存在 ``/`` 或 ``/flash`` 的内部 Flash 文件系统中。读写示例见 ``example/06-Peripherals/00-Storage/flash.py``；公共 SD 卡示例仅适用于支持 SD 卡的开发板。

该开发板的 manifest 将板级 ``mpython`` 模块冻结进固件。``imu``、``magnetometer``、``light`` 和 ``barometer`` 对象在首次 ``read()`` 时初始化原生驱动；``rfid.uid()`` 和钱包接口在首次调用时初始化读卡器。初始化及读写错误会向调用者报告。``imu``、``magnetometer`` 和 ``barometer`` 的返回值与单位与原生模块相同；``mpython.light.read()`` 返回单个 lux 值，``read_raw()`` 返回 ADC 原始值。此入口只管理由它初始化的驱动；使用期间不要从原生模块独立初始化或释放同一个驱动。

参考项目风格的 ``motion``、``accelerometer``、``gyroscope``、``magnetic`` 和 ``light`` 对象在首次使用时初始化，共用现有板级驱动和 Board Manager 的 I²C0；也可使用 ``MOTION``、``Magnetic`` 和 ``LTR_308ALS`` 类。加速度单位为 g，角速度为度/秒，磁场轴和磁场强度单位为 mG，轴方向与参考项目一致。修改加速度计和陀螺仪量程或 ODR 时会同步原生驱动的换算状态。两者的 ``set_offset()`` 将指定偏移写入 NVS；``magnetic.calibrate()`` 会显示两步操作提示、每步采样 15 秒，并将结果保存在内存中。本板 QMI8658 未连接中断，``wom_config()`` 和 ``irq()`` 会抛出 ``NotImplementedError``。``LTR_308ALS(i2c_bus=None, gain=1)`` 仅接受板载 I²C0，增益索引 0–4 对应 1×、3×、6×、9×、18×；更换增益前需释放已有光照实例。单个传感器、RFID 和按键示例位于 ``example/06-Peripherals/Sensors/``。

``mpython.screen()`` 首次调用时打开现有显示屏，结束后调用 ``mpython.screen_deinit()``；``lvgl_port`` 占用显示屏期间不能使用。``mpython.i2c()`` 返回共享板载 I²C0。``mpython.deinit()`` 释放此入口初始化的板载控制器、传感器、RFID 和显示屏，不会断开 Wi‑Fi 或释放 GPIO/I²C 对象及板载按键。

``mpython.uuid()`` 将 ``machine.unique_id()`` 返回的芯片出厂 MAC 转为不带分隔符的 12 位大写十六进制字符串，例如 ``"A1B2C3D4E5F6"``。它是硬件标识，并非随机生成的 UUID。

需要从 Python 直接访问寄存器的外设在内部调用 ``i2c()`` 获取 I²C0。原生传感器、RFID 和控制器驱动各自引用 Board Manager 中的同一条总线，不会新建或重新配置硬件总线。``LTR_308ALS`` 的可选 ``i2c_bus`` 参数为兼容参考项目而保留，并检查它是否为板载 I²C0；实际通信由原生驱动使用 Board Manager 句柄完成。

``wifi()`` 创建管理对象，其 ``sta`` 和 ``ap`` 分别是共享的 WLAN 接口。``connectWiFi(ssid, password, timeout=10000)`` 启用 STA，并等待最多 ``timeout`` 毫秒以获取 IP；超时会尝试取消连接并抛出 ``OSError``。与参考实现一样，连接成功后会通过 ``time.windows.com`` 尝试将 RTC 同步为 UTC 时间；NTP 重试可能使调用超过连接超时时间，同步失败不会断开 Wi-Fi。``disconnectWiFi()`` 断开连接并关闭 STA。``enable_APWiFi(essid, password=b'', channel=10)`` 启动热点：无密码时为开放热点，设置 8–63 字节密码时使用 WPA/WPA2；``disable_APWiFi()`` 关闭热点。STA、AP 与后台网络服务共享无线硬件，这些操作会影响现有网络连接。``try_connect_wifi(manager, ssid, password, times)`` 重试连接；``sync_ntp(utc=8, host='ntp1.aliyun.com', max_retries=5, retry_delay=1)`` 按指定的 UTC 小时偏移设置 RTC 并返回是否成功。示例位于 ``example/06-Peripherals/08-WiFi/``。

``mpython.screen`` 同时提供 mPython 风格的 ``TFT_displayer`` 接口，首次使用时初始化。它让 ``framebuf.FrameBuffer`` 和 ``image.Image`` 共用一块 RGB565 缓冲区；绘制后调用 ``show()`` 更新屏幕。缓冲区按屏幕实际尺寸分配，在显示对象被回收时释放。``DispChar``/``dispChar`` 使用内置 22 像素中文字体，无需启动 LVGL；``DispChar_font`` 接收横向、最高位在前的 font-to-py 字模。``draw_image`` 支持 ``image.Image`` 或受支持的图片路径，``bitmap`` 接收 RGB565 像素数据。``decode_png`` 对不超过屏幕尺寸的非交错 8 位灰度、RGB、索引色、灰度加透明度或 RGBA PNG 返回 ``(width, height, rgb565_buffer)``；完全透明像素使用背景色，其他透明度按不透明处理。``decode_png_internal(id)`` 解码参考项目的 0–73 号内置图标并返回相同元组，编号不存在时返回 ``None``。UTF-8 字体的换行和字形尺寸遵循 ``image.draw_string_utf8``，与参考板的 24 像素字体不同。

同一时刻只能有一个 ``TFT_displayer`` 占用显示屏。``screen_deinit()`` 或 ``screen.deinit()`` 释放显示屏；已有的缓冲区引用在回收前仍会占用内存。调用形式 ``screen(backlight=...)`` 仍返回原生显示接口。

``example/06-Peripherals/01-Display/`` 下的独立示例覆盖显示接口：

* ``tft_drawing.py``：绘图和中文入门。
* ``tft_shapes.py``：像素、线段、矩形、圆、三角形、椭圆、多边形和颜色。
* ``tft_text.py``：ASCII、中文、换行和简易自定义字体。
* ``tft_images.py`` 和 ``tft_icons.py``：帧缓冲、blit、位图、图像、PNG 和内置图标。
* ``tft_scroll.py``：滚动帧缓冲内容。
* ``tft_backlight.py``：原生显示屏尺寸、清屏、图像输出和背光控制。
* ``tft_manual.py``：显式创建和释放 ``TFT_displayer``。

``mpython.numberMap(x, a, b, c, d)`` 将区间 [a, b] 线性映射到 [c, d]，允许外推和反向区间，a 等于 b 时抛出 ``ZeroDivisionError``。``mpython.i2c.scan()`` 与 ``mpython.i2c().scan()`` 均访问板载 I²C0。需要原生总线对象时使用后者的 ``i2c()``。

``servo.Servo(0)`` 使用接口编号 P0，可用 P0–P4 和 P6。默认 50 Hz，首次调用 ``write_angle(90)`` 才输出位置脉冲。角度默认限于 0–180°，对应 750–2250 µs，请按舵机规格设置 ``min_us`` 和 ``max_us``。使用后调用 ``deinit()``。

``hcsr04.HCSR04(42, 43)`` 使用原始 GPIO 编号，分别连接触发和回波，可选 GPIO42–47，两个引脚须不同。回波输入须兼容 3.3 V。每次调用 ``distance_mm()`` 或 ``distance_cm()`` 都会重新测量，超时（默认 30000 µs）抛出 ``OSError``。舵机和测距示例共用 P0，请分开使用。

导入模块时，``button_a`` 将 BOOT 键的 GPIO61 配置为上拉输入，低电平表示按下。``Button(pin_num, reverse=False)`` 可用于其他 GPIO；``reverse=True`` 时高电平表示按下。``is_pressed()`` 读取当前按下状态，``value()`` 读取原始电平，``status()`` 在原始电平为低时返回 1。``was_pressed()`` 返回并清除按下标志，``get_presses()`` 返回并清除按下次数（最多累计 100 次）。按下和释放经过 10 毫秒消抖后，分别调度 ``event_pressed`` 和 ``event_released`` 回调，参数是底层 ``machine.Pin``；事件受 MicroPython 调度队列容量限制。``irq()`` 转发到底层引脚，设置新的处理函数会替换内部处理函数，使按键事件和计数停止更新。

.. code-block:: python

   from mpython import button_a

   button_a.event_pressed = lambda pin: print("按下", pin.value())
   button_a.event_released = lambda pin: print("释放", pin.value())
   print("当前按下:", button_a.is_pressed())
   print("按下次数:", button_a.get_presses())

``MPythonPin`` 使用 P 编号：P0–P4 和 P6 分别对应 GPIO42–47，支持 ``PinMode.IN``、``OUT``、``OUT_DRAIN``、``PWM`` 和 ``ANALOG``。映射值为 -1 的 P7–P18 没有 GPIO，不能使用；P5 是 ``button_a``，P19/P20 是板载共享 I²C，不由 ``MPythonPin`` 重新配置。数字输入使用 ``read_digital()`` 和 ``irq()``，数字输出使用 ``write_digital(value)``，PWM 使用 ``write_analog(duty, freq=1000)``（占空比 0–1023）。停止使用 PWM 后调用 ``deinit()`` 释放通道。同一 P 引脚同一时间只应由一个对象或外设管理。

S31 ADC 仅支持 0 dB 衰减，输入的单端量程约为 -2 V 至 2 V；连接外设前还需遵守芯片和电路的电气限制。``read_analog_mv()`` 返回芯片校准后的毫伏值；``read_analog()`` 将 0–2000 mV 线性映射到 0–4095，超出范围截断，因此与参考板的原始 ADC 数值并非完全相同。校准或硬件读取失败时会抛出异常。

.. code-block:: python

   from mpython import MPythonPin, PinMode

   sensor = MPythonPin(0, PinMode.ANALOG)  # P0 / GPIO42
   print(sensor.read_analog_mv(), sensor.read_analog())
   sensor.deinit()

.. code-block:: python

   import mpython

   try:
       print("六轴:", mpython.imu.read())
       print("磁场 (uT):", mpython.magnetometer.read())
       print("光照 (lux):", mpython.light.read())
       print("温度和气压:", mpython.barometer.read())
       print("RFID UID:", mpython.rfid.uid())
       print("Wi-Fi 已连接:", mpython.wifi().sta.isconnected())
   finally:
       mpython.deinit()

每块板在 ``boards/<BOARD>/manifest.py`` 中选择冻结的 Python 模块：``freeze()`` 将本地模块编译进固件，``include()`` 引用其他 manifest，``require()`` 解析 MicroPython 库包。C 模块通过板级配置和 ``micropython.cmake`` 单独注册。某块板冻结的模块不会自动出现在其他板的固件中。

Ledong Max S31 磁场和光照传感器
---------------------------------

板级 ``magnetometer`` 模块读取 I²C 地址为 ``0x30`` 的 MMC5603。调用 ``magnetometer.init()`` 后，``magnetometer.read()`` 返回传感器坐标系中的 ``(x, y, z)`` 磁场，单位为 µT；未进行校准或坐标轴转换。``light`` 模块读取地址为 ``0x53`` 的 LTR-308ALS；调用 ``light.init(1)`` 后，``light.read()`` 返回 ``(估算照度_lux, 原始_ADC值)``，按增益索引设置增益，积分时间为 100 ms。默认索引 1 对应 3 倍增益。照度估算假设光路无遮挡，外壳可能需要修正。两个模块均提供 ``deinit()``，软复位时也会释放共享总线引用。

Ledong Max S31 电池和电机
-------------------------

板级 ``shield`` 模块通过共享 I²C 总线与地址为 ``0x11`` 的 STM8 控制器通信。使用前调用 ``shield.init()``。``shield.battery_mv()`` 返回控制器提供的原始电池电压，单位为毫伏。``shield.set_motor(motor, speed)`` 接受 1 或 2 号电机，以及 -100 到 100 的整数速度；负数采用 8 位有符号补码，0 表示停止。``shield.power_off()`` 向控制器请求系统关机。``shield.deinit()`` 会停止由本模块控制的电机并释放总线引用；软复位时也会请求停止。API 会报告 I²C 错误，发生错误时无法保证停止命令已送达控制器。

``mpython`` 提供 ``battery.voltage()``（返回毫伏）、``motor.set_speed(number, speed)`` 和 ``power_off()``，它们共用一个按需初始化的控制器。``mpython.deinit()`` 会停止此控制器管理的电机并释放总线引用；失败时会报告错误，可再次调用重试。使用此入口管理控制器期间，不要独立初始化或释放原生 ``shield`` 模块。示例见 ``example/06-Peripherals/Sensors/battery.py`` 和 ``example/06-Peripherals/02-Servo/dc_motor.py``。

WebREPL 与 EV-MUX 网络控制
--------------------------

当前 ESP-VISION EV-MUX 运行态不支持传统 MicroPython WebREPL，ESP-IDF v5.5.6 构建也不例外。部分构建启用了 WebSocket 与内部 ``_webrepl`` 组件。ESP32_P4X_EYE 等部分板型未包含上游 ``webrepl`` Python 服务，ESP32_S3_EYE 的 manifest 则包含该服务；服务是否存在以及这些编译选项均不代表与 EV-MUX 的终端或文件传输兼容。

EV-MUX 的 Python 输入、输出与文件操作受唯一 owner 的连接、租约和 VM 代次校验约束。传统 WebREPL 的 ``dupterm`` 服务未实现此会话约定，因此不支持通过补装 Python 包或转发裸终端字节来绕过它。网络控制请使用 :doc:`../device-core/api` 的 TCP 传输。保留的 ``example/07-Network/00-WebREPL/webrepl.py`` 入口会在改变 Wi-Fi 或打开监听端口前退出，并说明这一限制。

.. toctree::
   :maxdepth: 1

   labplus
   labplus-wiki
