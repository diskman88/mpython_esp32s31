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

乐动掌控Max 启用低功耗蓝牙、ESP-NOW 和固定量程的 ``machine.ADC``，未启用 ``machine.ADCBlock``。开发板仍需具备相应网络硬件和固件配置，``network.WLAN`` 才能建立连接。

这些条件并非只由芯片决定，因此芯片选择器会过滤 ESP-VISION API 参考，但不代表标准 MicroPython 模块的完整清单。构建环境兼容性说明统一维护在项目 README 中。

芯片文档描述当前开发板配置共同采用的默认能力。自定义开发板或修改编译选项后的固件可能与已发布芯片页面不同；发生差异时应以固件配置为准。

Labplus Ledong V2
-----------------

乐动掌控V2 使用 ``idf.py --board LABPLUS_LEDONG_V2_S3 build`` 构建，固件前缀为 ``labplus_ledong_v2``。主控为 ESP32-S3，配备 16 MiB Flash 和 8 MiB 四线 PSRAM。320 × 172 的 JD9853 使用 SPI，片选固定为低电平。屏幕复位回调通过共享 I²C0 向扩展板 STM8（``0x11``）发送 ``0x04``。使用屏幕时请保持扩展板连接。用 ``mpython.touch_keys()`` 读取 FT6146 的六个独立触摸键。

上电或硬件复位时显示原版“乐动掌控 2.0”开机图。应用从 ``0x10000`` 开始，占 6,828 KiB。其余 9,492 KiB 分给 FAT 文件系统，起点为 ``0x6BB000``。语音识别与合成模型从 ``/flash/models/`` 加载。迁移旧分区前请备份文件。

用 ``sensor`` 采集 GC0328 的 QVGA 或 QQVGA 图像，可选 RGB565 或灰度。四个通用接口分别为 P0/P1、P2/P3、P4/P6、P8/P9。两个 I²C 插座共享 GPIO43/44。用 ``mpython.motor.set_speed(1, 0)`` 停止 M1，用 ``mpython.battery.voltage()`` 读取毫伏值。

Labplus mPython V3
------------------

使用 ``idf.py --board LABPLUS_MPYTHON_V3_S3 build`` 构建。掌控板3.0（掌控板V3）采用 ESP32-S3、16 MiB Flash 和 8 MiB 四线 PSRAM。320 × 172 的 JD9853 彩屏支持 display 和 LVGL。六个电容键与屏幕独立。使用 ``mpython`` 读取按键、光线、声音、运动和磁场数据，控制三颗 RGB 灯。I²C0 使用 GPIO43（SCL）和 GPIO44（SDA）。USB-OTG 提供 CDC 与 MSC。

选择与设备和版本匹配的 ``labplus_mpython_v3`` 镜像。仅更新应用前先核对分区表。从旧固件迁移前请备份文件。

Labplus Z20
------------

使用 ``idf.py --board LABPLUS_Z20 build`` 构建。主控 ESP32-S3R8 内置 8 MiB 八线 PSRAM，外接 16 MiB 四线 SPI Flash。USB CDC 承载 EV-MUX，USB MSC 提供 Flash 文件访问。为避免占用 I²C 引脚，固件关闭了 UART0 控制台。固件支持 320 × 240 的 ST7789 屏幕、图像处理、屏幕抓取和 ES8311 音频，未启用 ``sensor``、``lcd_touch``、UVC 和 SD 卡。

应用分区从 ``0x10000`` 开始，容量为 6,732 KiB。其余 9,588 KiB 为 FAT 文件系统，起点是 ``0x6A3000``。从旧布局（FAT 起点 ``0x810000``）迁移前，请先备份 ``/flash``。只烧录应用不会更新分区表，初始化新文件系统可能清除原有文件。

Z20 支持离线中文命令词识别（``audio.sr``）和中文语音合成（``audio.tts``）。按下文 ESP-SR 2.6.0 的打包和复制步骤，将 ``srmodels.bin`` 和 ``esp_tts_voice_data_xiaole.dat`` 放到 ``/flash/models/``。普通应用烧录不包含模型。运行 ``example/labplus/audio/z20_voice_colors.py``，提示音结束、屏幕显示“请说颜色”后直接说“红色”“绿色”或“蓝色”。示例自动开启下一轮识别，按 B 键退出。合成和识别依次运行，切换时释放合成模型。

每次开启录音时，固件将 ES8311 的 ADC 数字增益设为 +24 dB。播放音量独立调节。

Board Manager 启动时以 100 kHz 初始化 I²C0，软复位时保留总线。SC7U22（``0x18``）、ES8311（``0x19``）、MMC5603（``0x30``）与金手指 P19（SCL，GPIO43）、P20（SDA，GPIO44）上的外接模块共享总线。使用 ``machine.I2C(0)`` 或 ``mpython.i2c()`` 访问。修改引脚或频率会触发 ``ValueError``。

.. code-block:: python

   import mpython
   from machine import Pin

   print(mpython.PIN_MAP)
   print(Pin(Pin.board.P0, Pin.IN).value())
   print([hex(addr) for addr in mpython.i2c.scan()])
   print(mpython.imu.read())           # 三轴加速度（m/s²）、三轴角速度（度/秒）
   print(mpython.magnetometer.read())  # 三轴磁场（µT）

P5、P11 分别与低电平有效的 A、B 键共用。GPIO21 接蜂鸣器输入，未引到 J1。外接模块需要独立总线时，``I2C(1)`` 默认使用 P6/P7（SCL/SDA），``SPI(2)`` 默认使用 P13/P14/P15（SCK/MISO/MOSI），均按需初始化。屏幕占用 ``SPI(1)``。使用外接串口时，请显式指定空闲的 TX 和 RX 引脚。

轻量级界面组件库 lpui
--------------------------------

各板型固件均内置 ``lpui``。已配置 LCD 的板子可运行 ``example/labplus/ui/dashboard.py``，无需按键、触摸或摄像头。``screen.grid(cols, rows, col, row, colspan=1, rowspan=1, margin=0, gap=0)`` 按屏幕尺寸返回像素矩形 ``(x, y, w, h)``，行列从零开始，边距和间隔以像素为单位。固定坐标不会自动缩放。

AtomS3R-M12 和 ESP32_P4X_VISION 未配置板载 LCD，需通过 ``ui.Screen(lcd)`` 传入显示适配器，实现 ``width()``、``height()`` 和 ``write(frame, fit=False)``。可选实现 ``update(frame, regions=rectangles)`` 支持局部更新。按键和相机帧由应用根据实际硬件提供。

旧固件如已支持相应的图像和显示接口，可将整个 ``modules/labplus/lpui/`` 目录复制到板上的 ``/lib/lpui/``，包括 ``__init__.py``。如果之前使用单文件版 ``lpui.py`` 或 ``lpui.mpy``，先将旧文件移出导入路径，安装后重启解释器。已有程序可以继续使用 ``import lpui as ui``。表格、图表、绘图、动画、游戏和摄像头模块按需加载。运行 ``example/labplus/ui/z20_ui.py`` 可体验表格和专注计时。下例每短按一次 A 或 B 键，滑块就向左或向右移动一步。

带原生 LPUI 的固件支持 ``ui.Card`` 和 ``ui.box`` 的抗锯齿圆角、垂直渐变、透明度和柔和阴影。``gradient`` 指定渐变终点颜色，``alpha`` 取 0 到 255，``shadow`` 在矩形四边内侧各预留指定像素。修改样式后调用 ``card.invalidate()``。旧固件只能绘制普通色块。

.. code-block:: python

   import lpui as ui

   page = ui.Page()
   card = page.add(ui.Card(8, 8, 208, 80, (40, 86, 170), 16,
                           gradient=(22, 37, 82), alpha=230, shadow=5))
   page.add(ui.Label(24, 28, 168, 40, "ESP-VISION", scale=2))

.. code-block:: python

   import time
   import lpui as ui
   from mpython import button_a, button_b

   page = ui.Page()
   level = page.add(ui.Slider(16, 96, 288, 20, value=50))
   page.add(ui.Button(16, 180, 136, 40, "A", "-", on_click=lambda: level.adjust(-1)))
   page.add(ui.Button(168, 180, 136, 40, "B", "+", on_click=lambda: level.adjust(1)))
   with ui.Screen(keys=ui.Keys(button_a, button_b)) as screen:
       screen.show(page)
       while True:
           screen.update()
           time.sleep_ms(12)

每页的每个实体键只能绑定一个 ``Button``。``update()`` 轮询按键，短按、长按和持续按住时分别调用无参数回调 ``on_click``、``on_hold`` 和 ``on_repeat``。回调应尽快返回，可用 ``screen.show(page)`` 切换页面，用 ``toggle()`` 切换 ``Switch`` 或 ``CheckBox``，用 ``move(1)`` 选中 ``Menu`` 或 ``RadioGroup`` 的下一项。用 ``Label``、``Badge`` 和 ``Icon`` 显示文字与图标，用 ``ProgressBar.value`` 设置进度，用 ``Sparkline.push(sample)`` 追加采样值。

先释放其他程序占用的 LCD。退出 ``with`` 时，``Screen`` 会释放自己创建的显示对象。通过 ``Screen(lcd, ...)`` 传入的已有 LCD 由调用者管理。使用内置驱动时，``Screen()`` 与显示驱动共享一张 RGB565 画布，每像素 2 字节，Z20 上为 150 KiB。传入已有显示对象或使用旧驱动时，界面单独分配画布。首次绘制文字时分配可复用的 28 行缓冲，Z20 上为 17.5 KiB。仅在组件绘制时修改 ``screen.frame``，不要原地改变其尺寸或格式。绘制期间和绘制失败后，截屏暂停，直到下一次成功刷新。单行文字超出边界时会被裁剪。UTF-8 字体为变宽字体，居中和右对齐采用估算宽度。标签设为 ``scale=1`` 或 ``2`` 时使用等宽 ASCII 字体。

``Screen.update()`` 跳过无变化的帧，合并相邻的变化区域后调用 ``lcd.update()``。表格选区在可见范围内移动时，只重绘新旧单元格和受影响的行列标题。直接修改样式后，调用 ``widget.invalidate()`` 标记组件需要重绘。

切换页面、旧固件缺少 ``lcd.update()``、合并后的区域超过 16 个或占画布面积至少 75% 时，LPUI 会提交整帧。传输失败会抛出 ``OSError``，下一次刷新时自动重绘整页。

LPUI 本地 MP3 播放器
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

将本地 MP3 文件放在 ``/flash/music/``，在支持 LPUI 和掌控板 ``audio`` 播放接口的固件上运行 ``example/labplus/audio/z20_player.py``。播放器只扫描这一级目录，初始音量为 50，启动时不自动播放，无需联网或额外封面文件。没有歌曲时短按任一键重新扫描。歌曲时长根据 MP3 文件头估算，无法估算时显示 ``--:--``。动态彩条只表示播放状态，不测量实际音频电平。

短按 A 播放、暂停或继续，短按 B 切换下一首，长按 A 或 B 每次降低或提高 5 格音量。同时按 A+B 打开或关闭歌单。歌单中短按 B 下移，长按 B 连续移动，短按 A 播放选中歌曲，长按 A 返回并保留当前播放状态。

支持触摸的板型可点按歌单、歌曲行和屏幕控制按钮，使用加减按钮调节音量。界面至少需要 240 × 172 像素。Z20 使用实体按键。

图层、绘图与动画
~~~~~~~~~~~~~~~~

``page.add(widget)`` 把组件添加到底层。每次调用 ``page.layer()`` 都会在上方新建一个图层，用 ``layer.add(widget)`` 添加组件，设置 ``layer.visible`` 可整组显示或隐藏。同层组件按添加顺序绘制。出现遮挡时，LPUI 自下而上重新合成受影响的区域。各层共用屏幕画布。每个组件的边界固定，只能属于一个页面。

使用 ``Canvas.image`` 在窗口内绘图。窗口的 RGB565 缓冲每像素占 2 字节，绘图自动裁剪到窗口内。修改后，用局部坐标调用 ``invalidate((x, y, w, h))`` 标记变化区域，或调用 ``invalidate()`` 重绘整个窗口。``ImageView(x, y, w, h, image, fit="contain", roi=None)`` 引用已有图片。``contain`` 等比显示完整图片，``cover`` 居中裁剪铺满窗口，``stretch`` 拉伸至窗口大小。缩放和透明混合交给原生 ``Image.draw_image()`` 完成。

.. code-block:: python

   import time
   import lpui as ui

   page = ui.Page()
   plot = page.add(ui.Canvas(16, 20, 288, 120))
   plot.image.draw_circle(144, 60, 36, color=ui.MINT, fill=True)
   overlay = page.layer()
   overlay.add(ui.Badge(112, 64, 96, 32, "GO", scale=2))
   bar = page.add(ui.ProgressBar(16, 160, 288, 12))

   def level(value):
       bar.value = value

   page.schedule(ui.Animation(0, 100, 2000, level))
   page.schedule(ui.Timer(1000, lambda: setattr(overlay, "visible", False), repeat=False))
   with ui.Screen() as screen:
       screen.show(page)
       while True:
           screen.update()
           time.sleep_ms(12)

``Screen.update()`` 在调用线程推进当前页面的任务。``Timer(interval_ms, callback)`` 每次更新最多触发一次，跳过错过的周期。``Animation(start, end, duration_ms, callback)`` 在整数值变化时回调。``Animation.frames(images, interval_ms, callback)`` 循环播放预先加载的图片序列。用 ``task.pause()`` 和 ``task.resume()`` 暂停和继续，用 ``page.unschedule(task)`` 移除任务。一次性任务结束后自动移除，需要复用时调用 ``task.restart()`` 后重新调度。

游戏与摄像头示例
~~~~~~~~~~~~~~~~

在 Z20 上运行 ``example/labplus/ui/z20_game.py`` 体验《星港快递》。按 B 开始、暂停、继续或再玩一局。按 A 换轨，暂停或结束时按 A 复位。目标是在撞到三颗雷之前收集 30 颗星。游戏每 40 毫秒请求推进一步。``GameView`` 将精灵限制在窗口内，按瓦片和精灵顺序重绘新旧位置。``Sprite.move_to(x, y)`` 使用窗口内的局部坐标。索引精灵可以使用各含 256 项的 RGB565 调色板和灰度透明度表。用 ``TileMap.set(row, column, index)`` 更换单个瓦片。``Collision.rect(a, b)`` 检测精灵矩形是否重叠，``Collision.circle(x1, y1, r1, x2, y2, r2)`` 检测两圆是否重叠或相切。

在带摄像头和触摸屏的 480 × 854 乐动掌控 Max 上运行 ``example/labplus/ui/camera_dashboard.py``。页面组合了取景窗口、叠加标签、实时帧率和趋势图，可触控切换镜像、翻转、暂停和退出。Z20 没有板载摄像头。相机初始化和关闭由应用负责。``CameraView(16, 88, 448, 336, sensor.snapshot, interval=80)`` 每 80 毫秒最多请求一帧 RGB565 图像，立即缩放到一块可复用的 294 KiB 缓冲区。隐藏窗口或调用 ``pause()`` 后停止请求新帧，缓存仍可恢复被标签遮挡的像素。调用 ``resume()`` 后在下次可见更新时取新帧。

表格与 CSV
~~~~~~~~~~

``Table`` 接收非空矩形数据，按字符串存储单元格内容，不计算公式。行列索引从 0 开始，``table.select(0, 0)`` 选中 A1，``table.value`` 可读写选中单元格。最多支持 256 行、26 列，总计不超过 4096 个单元格，每格最多 256 个字符。使用 ``table.load_csv(stream)`` 和 ``table.write_csv(stream)`` 读写 CSV，传入已打开的文本流。

在表格示例中，短按 A 换列，长按 A 换行，短按 B 编辑。整数编辑时 A 减一、B 加一，文本编辑时 A 轮换字符、B 追加字符、长按 A 删除。长按 B 确认修改。文本可显示中文，按键输入提供数字、大写英文字母、空格、句点和减号。

浏览时长按 B 打开菜单，按 A 选项、B 确认。导入时从板上根目录选择 UTF-8 CSV 文件。读取上限为 65535 个字符（不含文件头 BOM），缺失的尾列用空字符串补齐。成功载入将替换内存中的表格。需要保留修改时，请先选择“导出 CSV”，程序会依次新建 ``/sheet001.csv`` 至 ``/sheet999.csv``，使用带 BOM 的 UTF-8 和 CRLF 换行。导入和导出均保留原始字段文本。请在电子表格软件中按文本方式导入含前导零或公式字符的列。

“显示设置”可切换行趋势图、按键连发及选中颜色。“专注计时”用 A 调整时长或重置，B 启动或暂停。长按 B 回到菜单。

乐动掌控Max LCD
------------------

2.95 英寸 ST7102 屏幕的分辨率为 480 × 854，ESP32-S31 以 30 MHz 输出 16 位 RGB565，屏端使用 RGB666 输入模式。1071 行的垂直周期需要 ESP-IDF PARLIO VSYNC 补丁。RGB 数据 GPIO 映射需与实际接线一致。

乐动掌控Max 共享 I²C
------------------------

``machine.I2C(0)`` 和 ``machine.I2C(0, freq=100000)`` 复用同一条硬件总线，SCL 为 GPIO24，SDA 为 GPIO25。地址探测、寄存器传输以及板载音频、触摸、摄像头和 RFID 驱动均使用 100 kHz。从第一次创建开始，指定其他频率或引脚都会触发 ``ValueError``。Board Manager 保留跨 MicroPython 软复位的板级引用，各驱动只释放自己的资源。I²C0 不支持从设备模式，其他硬件 I²C 控制器不能占用这两个引脚。本板的硬件 I²C 不支持 ``stop=False``。请勿通过 ``SoftI2C`` 或其他接口独立驱动这两个引脚。

.. code-block:: python

   from machine import I2C

   i2c = I2C(0, freq=100000)
   print([hex(address) for address in i2c.scan()])

MFRC522 读卡器
-------------------

板载和外接 MFRC522 共用 ``rfid.Reader``。启用驱动后，外接模块使用 ``reader = rfid.Reader(bus, address=0x2f)``。传入已配置的硬件 ``machine.I2C``，按实际模块修改 7 位地址。驱动使用软件复位，硬件复位脚须保持非复位状态。当前不支持 SPI 或 ``SoftI2C``。用 ``reader.uid()`` 获取 UID 字节串，无卡时返回 ``None``。钱包方法与下文板载接口参数一致。用完调用 ``reader.deinit()``。

乐动掌控Max 的板载读卡器使用 I²C0（SCL GPIO24、SDA GPIO25），地址为 ``0x2f``。可直接用 ``mpython.rfid.uid()`` 或以下板载接口。同地址的外接模块须用另一条总线，例如空闲的 I²C1。不同板型请查本板引脚表。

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

公共音频模块
--------------------

启用 ``audio`` 的固件使用同一套播放、录音和响度接口。应用无须指定 codec、I²C 或 I²S 引脚。Board Manager 根据各板 ``bmgr/board_devices.yaml`` 中的 ``audio_dac`` 和 ``audio_adc`` 配置创建设备，总线和引脚在 ``bmgr/board_peripherals.yaml`` 中定义。乐动掌控Max 用 ES8389 驱动适配 ES8390，麦克风增益设置为 36 dB。

调用 ``audio.init('play')`` 或 ``audio.init('record')``，然后使用 ``audio.write(buffer)`` 播放或 ``audio.readinto(buffer)`` 录音。数据格式为 16 kHz、双声道交错、有符号 16 位小端 PCM；缓冲区长度必须是四字节帧的整数倍。播放音量使用 ``audio.volume(0..100)`` 设置。切换模式前调用 ``audio.deinit()``；软复位时也会释放音频资源。

``audio.record(file_name, record_time=5, bits_per_sample=16, channels=1, sampleRate=16000)`` 按文件扩展名录制 WAV 或 Ogg/Opus，并覆盖同名文件。录音支持 16 kHz、16 位、单声道或双声道采样。Opus 最后不足一包时会补静音；录音失败可能留下不完整文件。``audio.recorder_init()`` 和 ``audio.recorder_deinit()`` 可在多次录音之间保持设备打开。

统一录音示例位于 ``example/06-Peripherals/09-Audio/record.py``，修改文件名后缀即可选择 ``.wav``、``.ogg`` 或 ``.opus``。内部 ``_audio_codec`` 模块提供 Opus 编码器和 Ogg 封装器，应用代码无需导入。

调用 ``audio.player_init()`` 后，``audio.play(source)`` 使用 GMF 在后台播放本地路径、文件 URI 或 HTTP(S) URL，支持 PCM WAV、MP3 解码和 Ogg/Opus。Ogg/Opus 源可使用 ``.ogg`` 或 ``.opus`` 扩展名，也支持带查询参数或片段的 URL。使用 ``pause()``、``resume()``、``stop()`` 和 ``player_status()`` 控制播放。HTTPS 需要有效的服务器证书和正确的设备时间。播放期间独占音频设备；本地播放持有存储 I/O 屏障，将存储交给主机写入前应先结束播放。本地播放示例位于 ``example/06-Peripherals/09-Audio/play.py``，同目录的 ``network_play.py`` 展示 Wi-Fi 连接和网络播放。

乐动掌控Max 使用 ES8389 兼容驱动时，歌曲正常结束或调用 ``audio.stop()`` 会释放播放任务和文件。15 秒内切歌会复用 I²S 发送通道。连续空闲 15 秒后，播放器关闭发送通道并保留编解码器对象，下次播放自动重新打开通道。此操作不保证芯片进入低功耗状态。暂停播放不会启动空闲计时。

无需继续播放时，先调用 ``audio.stop()``，再调用 ``audio.player_deinit()`` 完整释放空闲输出。切换到录音或软复位也会释放它。录音和原始 PCM 仍使用各自的释放接口。

语音识别、合成和小智是可选功能。以下模型和分区说明适用于乐动掌控Max 的标准配置。

乐动掌控Max 的 16 MiB Flash 中，应用从 ``0x10000`` 开始，大小为 ``0x87D000``。FAT 从 ``0x88D000`` 开始，大小为 ``0x773000``。语音和视觉模型共享文件系统，固件不预装模型。

对于实装 32 MiB Flash 的乐动掌控Max，使用独立的空构建目录，在 ``idf.py`` 的 ``build`` 前加 ``-DESP_VISION_LEDONG_FLASH_32MB=ON``。应用分区和 FAT 起点保持不变，FAT 大小增至 ``0x1773000``。首次安装需同时写入引导程序、分区表和应用。更换布局前请备份文件，仅更新应用不会扩容已有文件系统。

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

乐动掌控Max 六轴和气压计
---------------------------

乐动 MAX 的 SC7U22 使用 I²C0 地址 0x18。``mpython.imu.read()`` 返回 ``ax, ay, az, gx, gy, gz``，前三项单位为 m/s²，后三项为 °/s。旧程序需移除第七项芯片温度。默认量程为 ±4 g 和 ±250 °/s。``mpython.barometer.read()`` 返回温度（°C）和气压（Pa）。独立的 SPL06 可使用 0x76 或 0x77。

乐动掌控Max mpython 外设入口
--------------------------------

乐动掌控Max 没有板载 SD 卡，固件关闭 SD 卡初始化；文件可保存在 ``/`` 或 ``/flash`` 的内部 Flash 文件系统中。读写示例见 ``example/06-Peripherals/00-Storage/flash.py``；公共 SD 卡示例仅适用于支持 SD 卡的开发板。

固件内置的 ``mpython`` 在首次使用时将 ``mpython.i2c()`` 传给传感器和控制器驱动。旧的独立模块 ``imu``、``barometer``、``magnetometer``、``light``、``shield`` 已移除。板载器件直接使用下方的板载对象，无需重复实例化。RFID 读卡器按需初始化。初始化和读写错误会向调用者报告。

参考项目风格的 ``motion``、``accelerometer``、``gyroscope``、``magnetic`` 和 ``light`` 对象在首次使用时初始化，共用现有板级驱动和 Board Manager 的 I²C0；也可使用 ``MOTION``、``Magnetic`` 和 ``LTR_308ALS`` 类。加速度单位为 g，角速度为度/秒，磁场轴和磁场强度单位为 mG，轴方向与参考项目一致。修改加速度计和陀螺仪量程 时会同步公共驱动的换算状态。两者的 ``set_offset()`` 将指定偏移写入 NVS；``magnetic.calibrate()`` 会显示两步操作提示、每步采样 15 秒，并将结果保存在内存中。旧接口 ``get_fw_version()``、``set_resolution()``、``set_ODR()``、``wom_config()`` 和 ``irq()`` 会抛出 ``NotImplementedError``。``LTR_308ALS(i2c_bus=None, gain=1)`` 默认使用板载 I²C0，增益索引 0–4 对应 1×、3×、6×、9×、18×；更换增益前需释放已有光照实例。单个传感器、RFID 和按键示例位于 ``example/06-Peripherals/Sensors/``。

``mpython.i2c()`` 返回共享板载 I²C0。``mpython.deinit()`` 释放板载控制器、传感器和 RFID 资源。显示、Wi-Fi 和外接 GPIO 由创建它们的程序管理。

``mpython.uuid()`` 将 ``machine.unique_id()`` 返回的芯片出厂 MAC 转为不带分隔符的 12 位大写十六进制字符串，例如 ``"A1B2C3D4E5F6"``。它是硬件标识，并非随机生成的 UUID。

``modules/labplus/`` 中的公共 Python 驱动接收调用方传入的 ``machine.I2C`` 或 ``machine.SoftI2C`` 实例作为第一个参数。驱动不配置引脚，也不释放总线。外接时按目标板的引脚映射选择空闲引脚。板载实例与 RFID 等原生组件共用 Board Manager 管理的 I²C0。

使用 ``network.WLAN(network.STA_IF)`` 连接无线网络，使用 ``network.WLAN(network.AP_IF)`` 创建热点。通过 ``sta.isconnected()`` 判断是否已联网。需要校时时，在联网后显式调用 ``ntptime.settime()`` 并单独处理失败。参见 ``example/06-Peripherals/08-WiFi/``。

使用 ``image.Image`` 绘图，调用 ``display.Display`` 实例的 ``write(img)`` 刷新屏幕。中文使用 ``img.draw_string_utf8()``。需要逐字节访问像素时使用 ``img.bytearray()``。详见 :doc:`labplus`。

乐动掌控Max 的 ``image.load(source, background=0)`` 可从路径或字节缓冲区读取非交错 8 位 PNG 和基线 JPEG，返回 RGB565 格式的 ``image.Image``。PNG 的透明和半透明像素会与 RGB565 背景色混合，默认背景为黑色。渐进式 JPEG 需要先转换为基线 JPEG。编码数据最多 2 MiB，长边最多 854 像素，总像素数最多 480 × 854。解码需要额外内存，建议按显示尺寸准备图片。

.. code-block:: python

   import display
   import image

   img = image.load("/flash/photo.png", background=0xffff)
   lcd = display.Display()
   try:
       lcd.write(img)
   finally:
       lcd.deinit()

``example/06-Peripherals/01-Display/`` 下的独立示例覆盖显示接口：

* ``image_drawing.py`` 演示基础绘图和中文显示。
* ``image_shapes.py`` 用不同颜色绘制像素、线段、矩形、圆、三角形、椭圆和多边形。
* ``image_text.py`` 演示 ASCII、中文与自动换行。
* ``image_overlay.py`` 演示透明叠图、二值位图和从内存解码 PNG。
* ``image_decode.py`` 依次查找 ``/flash/photo.jpg`` 和 ``/flash/photo.png``。两个文件都不存在时，显示内置四色 PNG 测试图。
* ``image_scroll.py`` 滚动图像并清空新露出的区域。
* ``display_backlight.py`` 演示读取屏幕尺寸、清屏、显示图像和调节背光。
* ``display_lifecycle.py`` 演示创建和释放 ``display.Display``。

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

乐动掌控Max 的丝印 P0、P1、P2、P3、P4、P6 依次对应 GPIO42–47。P5 用于按键 A，P19、P20 分别是共享 I²C0 的 SCL、SDA。P7–P18 未引出。其他板请查看各自的 ``mpython.PIN_MAP``。裸数字是原生 GPIO，驱动仅接收转换后的编号。

本板的 ``machine.ADC`` 使用固定 0 dB 衰减。``read_uv()`` 返回校准后的微伏值，``read()`` 和 ``read_u16()`` 将 0–2000 mV 分别线性映射到 0–4095 和 0–65535，超出范围截断。校准或读取失败会抛出异常。接线前请核对电气限制。

.. code-block:: python

   from machine import ADC, Pin
   from mpython import PIN_MAP

   sensor = ADC(Pin(PIN_MAP["P0"]))
   try:
       print(sensor.read_uv(), sensor.read_u16())
   finally:
       sensor.deinit()

.. code-block:: python

   import mpython
   import network

   try:
       print("六轴:", mpython.imu.read())
       print("磁场 (uT):", mpython.magnetometer.read())
       print("光照 (lux):", mpython.light.read())
       print("温度和气压:", mpython.barometer.read())
       print("RFID UID:", mpython.rfid.uid())
       print("Wi-Fi 已连接:", network.WLAN(network.STA_IF).isconnected())
   finally:
       mpython.deinit()

每块板在 ``boards/<BOARD>/manifest.py`` 中选择冻结的 Python 模块：``freeze()`` 将本地模块编译进固件，``include()`` 引用其他 manifest，``require()`` 解析 MicroPython 库包。C 模块通过板级配置和 ``micropython.cmake`` 单独注册。某块板冻结的模块不会自动出现在其他板的固件中。

乐动掌控Max 磁场和光照传感器
---------------------------------

``mpython.magnetometer.read()`` 按传感器原始轴方向返回未经校准的 ``(x, y, z)``，单位为 µT。``mpython.light.read()`` 返回估算照度（lux），``mpython.light.read_raw()`` 返回 ADC 原始值。公共驱动类是 ``mmc5603.MMC5603(bus, address=0x30)`` 和 ``ltr308.LTR308(bus, gain=1, address=0x53)``。后者调用一次 ``read()`` 返回 ``(lux, raw)``，默认增益为 3 倍。外壳遮挡可能需要校正照度。

乐动掌控Max 电池和电机
-------------------------

地址为 ``0x11`` 的 STM8 管理电池、电机与电源。公共类 ``stm8.STM8(bus, address=0x11)`` 提供 ``battery_mv()``、``set_motor(motor, speed)``、``power_off()`` 和 ``deinit()``。电机编号为 1 或 2，速度为 -100 至 100 的整数，0 表示停止。请在 ``finally`` 中调用 ``deinit()``。乐动掌控Max 软复位时也会尝试停止通过该驱动启动的电机。若总线故障，停机命令可能无法送达。

板载接口 ``mpython.battery.voltage()``（毫伏）、``mpython.motor.set_speed(number, speed)`` 和 ``mpython.power_off()`` 共用同一个控制器。``mpython.deinit()`` 会停止该实例控制的电机，失败时可重试。参见 ``example/06-Peripherals/Sensors/battery.py`` 和 ``example/06-Peripherals/02-Servo/dc_motor.py``。

WebREPL 与 EV-MUX 网络控制
--------------------------

当前 ESP-VISION EV-MUX 运行态不支持传统 MicroPython WebREPL，ESP-IDF v5.5.6 构建也不例外。部分构建启用了 WebSocket 与内部 ``_webrepl`` 组件。ESP32_P4X_EYE 等部分板型未包含上游 ``webrepl`` Python 服务，ESP32_S3_EYE 的 manifest 则包含该服务；服务是否存在以及这些编译选项均不代表与 EV-MUX 的终端或文件传输兼容。

EV-MUX 的 Python 输入、输出与文件操作受唯一 owner 的连接、租约和 VM 代次校验约束。传统 WebREPL 的 ``dupterm`` 服务未实现此会话约定，因此不支持通过补装 Python 包或转发裸终端字节来绕过它。网络控制请使用 :doc:`../device-core/api` 的 TCP 传输。保留的 ``example/07-Network/00-WebREPL/webrepl.py`` 入口会在改变 Wi-Fi 或打开监听端口前退出，并说明这一限制。

.. toctree::
   :maxdepth: 1

   labplus
   labplus-wiki
