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

Ledong Max S31 六轴和气压计
---------------------------

板级 ``imu`` 和 ``barometer`` 模块使用共享硬件 I²C 总线。``imu.init()`` 默认地址为 ``0x6b``，``barometer.init()`` 默认为 ``0x76``；如需使用芯片支持的另一个 7 位地址，可传入位置参数。``imu.read()`` 返回 ``(ax, ay, az, gx, gy, gz, temperature)``，单位分别为 m/s²、度/秒和 °C，坐标轴不做重映射。``barometer.read()`` 返回 ``(temperature, pressure)``，单位为 °C 和 Pa。两个模块均提供 ``deinit()``；软复位时也会释放各自的总线引用。

Ledong Max S31 磁场和光照传感器
---------------------------------

板级 ``magnetometer`` 模块读取 I²C 地址为 ``0x30`` 的 MMC5603。调用 ``magnetometer.init()`` 后，``magnetometer.read()`` 返回传感器坐标系中的 ``(x, y, z)`` 磁场，单位为 µT；未进行校准或坐标轴转换。``light`` 模块读取地址为 ``0x53`` 的 LTR-308ALS；调用 ``light.init()`` 后，``light.read()`` 返回 ``(估算照度_lux, 原始_ADC值)``，增益为 3 倍，积分时间为 100 ms。照度估算假设光路无遮挡，外壳可能需要修正。两个模块均提供 ``deinit()``，软复位时也会释放共享总线引用。

Ledong Max S31 电池和电机
-------------------------

板级 ``shield`` 模块通过共享 I²C 总线与地址为 ``0x11`` 的 STM8 控制器通信。使用前调用 ``shield.init()``。``shield.battery_mv()`` 返回控制器提供的原始电池电压，单位为毫伏。``shield.set_motor(motor, speed)`` 接受 1 或 2 号电机，以及 -100 到 100 的整数速度；负数采用 8 位有符号补码，0 表示停止。``shield.power_off()`` 向控制器请求系统关机。``shield.deinit()`` 会停止由本模块控制的电机并释放总线引用；软复位时也会请求停止。API 会报告 I²C 错误，发生错误时无法保证停止命令已送达控制器。

WebREPL 与 EV-MUX 网络控制
--------------------------

当前 ESP-VISION EV-MUX 运行态不支持传统 MicroPython WebREPL，ESP-IDF v5.5.6 构建也不例外。部分构建启用了 WebSocket 与内部 ``_webrepl`` 组件。ESP32_P4X_EYE 等部分板型未包含上游 ``webrepl`` Python 服务，ESP32_S3_EYE 的 manifest 则包含该服务；服务是否存在以及这些编译选项均不代表与 EV-MUX 的终端或文件传输兼容。

EV-MUX 的 Python 输入、输出与文件操作受唯一 owner 的连接、租约和 VM 代次校验约束。传统 WebREPL 的 ``dupterm`` 服务未实现此会话约定，因此不支持通过补装 Python 包或转发裸终端字节来绕过它。网络控制请使用 :doc:`../device-core/api` 的 TCP 传输。保留的 ``example/07-Network/00-WebREPL/webrepl.py`` 入口会在改变 Wi-Fi 或打开监听端口前退出，并说明这一限制。
