Chip and Board Support
======================

:link_to_translation:`zh_CN:[中文]`

ESP-VISION documentation is built separately for each supported chip. Select the chip used by the board firmware so that the documented modules and APIs match the default build.

Supported Development Boards
----------------------------

.. note::

   Current standard prebuilt ESP32-P4 firmware supports silicon revisions v3.1–v3.99. This is the chip revision reported by esptool, not a board or module silkscreen version. Check the exact image's revision bounds before flashing; a board name or a generic v3.x label alone is insufficient.

   No prebuilt firmware is provided here for ESP32-P4 v1.3. Users who need it must build and validate their own firmware: select the matching board, enable ``CONFIG_ESP32P4_SELECTS_REV_LESS_V3`` in menuconfig, choose a minimum revision compatible with the chip, and rebuild both the bootloader and application. IDF's pre-v3 and v3.x targets are mutually incompatible. Do not force-flash a v3.x image or patch its revision header to bypass checks.

.. include:: _generated/boards.rst

Chip Versus Board Capabilities
------------------------------

The selected chip controls chip-level source selection. For example, ``h264`` and ``rtsp`` are added by ``micropython.cmake`` only when ``IDF_TARGET`` is ``esp32p4``. A board profile can further enable or disable features such as the ZXing-C++ barcode backend through ``boards/<BOARD>/board.cmake``.

The API navigation and chip-specific symbol conditions are generated from these build files. This makes ``micropython.cmake``, ``boards/*/port/mpconfigboard.cmake``, and board ``board.cmake`` files authoritative for ESP-VISION API availability.

Standard MicroPython Features
-----------------------------

Standard MicroPython features use a separate configuration path: ``overlay/micropython/ports/esp32/mpconfigport.h`` plus each board's ``mpconfigboard.h``. The table above indexes the explicitly enabled baseline features from those files, while additional conditions can depend on chip capabilities and firmware configuration.

Ledong Max enables Bluetooth LE, ESP-NOW and fixed-range ``machine.ADC`` and leaves ``machine.ADCBlock`` disabled. A board must still provide suitable networking hardware and firmware configuration before ``network.WLAN`` can connect.

Because these conditions are not determined solely by the chip, the chip selector filters the ESP-VISION API reference but does not represent a complete standard MicroPython module manifest. Build-environment compatibility details are maintained in the project README.

The chip documentation describes the defaults shared by the current board profiles. A custom board or modified build option can therefore differ from the published chip page. When that happens, the firmware configuration is authoritative.

Labplus Ledong V2
-----------------

Build with ``idf.py --board LABPLUS_LEDONG_V2_S3 build`` and select the matching ``labplus_ledong_v2`` image. This ESP32-S3 board has 16 MiB flash and 8 MiB quad PSRAM. The 320 × 172 JD9853 uses SPI with fixed CS. Its reset callback sends command ``0x04`` to the extension STM8 at ``0x11`` on shared I²C0. Keep the extension connected. The FT6146 supplies six independent keys through ``mpython.touch_keys()``.

On hardware reset the original Ledong 2.0 logo appears before the application starts. The application has 6,828 KiB at ``0x10000``. FAT uses the remaining 9,492 KiB at ``0x6BB000``. Speech models load from ``/flash/models/``. Back up files before migrating from the legacy partition layout.

Use ``sensor`` for the GC0328 at QVGA or QQVGA in RGB565 or grayscale. The four general connectors pair P0/P1, P2/P3, P4/P6 and P8/P9. Two I²C sockets share GPIO43/44. Use ``mpython.motor.set_speed(1, 0)`` to stop M1 and ``mpython.battery.voltage()`` to read millivolts.

Labplus mPython V3
------------------

Build with ``idf.py --board LABPLUS_MPYTHON_V3_S3 build``. This ESP32-S3 board uses 16 MiB flash and 8 MiB quad PSRAM. The 320 × 172 JD9853 supports display and LVGL. The six capacitive keys operate independently of the screen. Use ``mpython`` for buttons, RGB LEDs, light, sound, motion and magnetic field readings. I²C0 uses GPIO43 (SCL) and GPIO44 (SDA). USB-OTG provides CDC and MSC.

Select ``labplus_mpython_v3`` images matching the device and version. Check the partition layout before updating the application alone. Back up files before migrating from legacy firmware.

Labplus Z20
------------

Build with ``idf.py --board LABPLUS_Z20 build``. The ESP32-S3R8 uses 8 MiB octal PSRAM and 16 MiB quad SPI flash. USB CDC carries EV-MUX and USB MSC exposes the flash filesystem. UART0 console output is disabled to keep the I²C pins free. The firmware supports the 320 × 240 ST7789 display, image processing, screen capture and ES8311 audio. It omits ``sensor``, ``lcd_touch``, UVC and SD card support.

The application partition starts at ``0x10000`` and holds 6,732 KiB. The FAT filesystem starts at ``0x6A3000`` and occupies the remaining 9,588 KiB. Back up ``/flash`` before migrating from the old FAT offset of ``0x810000``. Flashing only the application leaves the existing partition table in place. Initializing the new filesystem can erase existing files.

Z20 supports offline Mandarin commands (``audio.sr``) and speech synthesis (``audio.tts``). Follow the ESP-SR 2.6.0 packing and copying instructions below to put ``srmodels.bin`` and ``esp_tts_voice_data_xiaole.dat`` in ``/flash/models/``. The application image excludes these files. Run ``example/labplus/audio/z20_voice_colors.py``. After the spoken prompt, wait for “请说颜色” and say “红色” (red), “绿色” (green) or “蓝色” (blue). The example listens again automatically. Press B to exit. Recognition starts after playback and releases the synthesis model to save memory.

The firmware sets the ES8311 ADC digital gain to +24 dB each time it opens the recording input. Playback volume is independent.

Board Manager initializes I²C0 once at 100 kHz and retains it across soft resets. The SC7U22 (``0x18``), ES8311 (``0x19``), MMC5603 (``0x30``) and external devices on P19 (SCL, GPIO43) and P20 (SDA, GPIO44) share the bus. Use ``machine.I2C(0)`` or ``mpython.i2c()``. Changing these pins or the bus frequency raises ``ValueError``.

.. code-block:: python

   import mpython
   from machine import Pin

   print(mpython.PIN_MAP)
   print(Pin(Pin.board.P0, Pin.IN).value())
   print([hex(addr) for addr in mpython.i2c.scan()])
   print(mpython.imu.read())           # ax, ay, az (m/s²), gx, gy, gz (degrees/s)
   print(mpython.magnetometer.read())  # x, y, z (µT)

P5 and P11 share the active-low A and B buttons. GPIO21 feeds the buzzer and is not connected to J1. For a separate expansion bus, ``I2C(1)`` defaults to P6/P7 (SCL/SDA) and ``SPI(2)`` defaults to P13/P14/P15 (SCK/MISO/MOSI). They are initialized on request. The display uses ``SPI(1)``. Specify free TX and RX pins when using an external UART.

Lightweight UI with lpui
--------------------------------

All boards freeze ``lpui``. Run ``example/labplus/ui/dashboard.py`` on a configured LCD without keys, touch or a camera. ``screen.grid(cols, rows, col, row, colspan=1, rowspan=1, margin=0, gap=0)`` returns a pixel rectangle ``(x, y, w, h)`` using zero-based cells and pixel margins and gaps. Fixed coordinates are not rescaled.

On AtomS3R-M12 and ESP32_P4X_VISION, supply a display adapter to ``ui.Screen(lcd)`` with ``width()``, ``height()`` and ``write(frame, fit=False)``. Optionally implement ``update(frame, regions=rectangles)`` for partial writes. Keys and camera frames depend on the application and hardware.

For older firmware with compatible image and display APIs, copy the ``modules/labplus/lpui/`` directory to ``/lib/lpui/`` on the board, including ``__init__.py``. If upgrading from a single ``lpui.py`` or ``lpui.mpy``, move the old file out of the import path and restart the interpreter. Existing programs can keep using ``import lpui as ui``. The package loads the table, chart, graphics, animation, game and camera modules on demand. Run ``example/labplus/ui/z20_ui.py`` to try the table and focus timer. This smaller example moves a slider one step left or right each time you tap A or B.

On firmware with native LPUI, ``ui.Card`` and ``ui.box`` support antialiased rounded corners, a vertical gradient ending at ``gradient``, ``alpha`` from 0 to 255 and a soft shadow. The shadow reserves ``shadow`` pixels inside each edge. Call ``card.invalidate()`` after changing a style. Older firmware supports plain boxes only.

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

Each page can bind one ``Button`` per key. ``update()`` polls the keys and calls ``on_click``, ``on_hold`` or ``on_repeat`` without arguments. Keep callbacks short. They can switch pages with ``screen.show(page)``, call ``toggle()`` on a ``Switch`` or ``CheckBox``, or call ``move(1)`` on a ``Menu`` or ``RadioGroup``. Use ``Label``, ``Badge`` and ``Icon`` for captions and symbols, ``ProgressBar.value`` for a level and ``Sparkline.push(sample)`` for recent readings.

Release any previous LCD owner first. The context manager closes the display it creates. If you pass an existing LCD to ``Screen(lcd, ...)``, you retain ownership. With the built-in driver, ``Screen()`` and the direct display share one RGB565 canvas (two bytes per pixel, 150 KiB on Z20). A supplied display or older driver uses a separate UI canvas. Text adds one reusable 28-row strip (17.5 KiB on Z20). Only draw to ``screen.frame`` inside widget rendering. Do not resize or convert it in place. Capture is unavailable during painting or after a failed paint until the next successful refresh. Single-line text clips to its bounds. Center and right alignment are approximate for the proportional UTF-8 font. Set ``scale=1`` or ``2`` on labels for fixed-width ASCII.

``Screen.update()`` skips unchanged frames and merges nearby changed rectangles for ``lcd.update()``. Moving a table selection within the viewport redraws only the old and new cells and the affected headers. Call ``widget.invalidate()`` after changing a style directly.

LPUI writes a full frame on page switches, on firmware without ``lcd.update()``, or when the merged regions exceed 16 or cover at least 75% of the canvas. A transfer error raises ``OSError``. The next refresh repaints the entire page.

Local MP3 player with LPUI
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Copy local MP3 files to ``/flash/music/`` and run ``example/labplus/audio/z20_player.py`` with LPUI and the Labplus ``audio`` player API. The example scans this directory only, starts without playback at volume 50 and needs no network or artwork files. If the directory is empty, tap either button to rescan. Duration is estimated from the MP3 header when available. The animated bars indicate playback and do not measure audio levels.

Tap A to play, pause or resume. Tap B for the next track. Hold A or B to lower or raise the volume in steps of five. Press A and B together to open or close the playlist. In the list, B advances the highlight, holding B repeats, A starts the selected track and holding A returns without changing playback.

On boards with touch support, tap the playlist button, a song row or the on-screen controls. Use + and - for volume. The layout requires at least 240 × 172 pixels. Z20 uses the physical buttons.

Layers, graphics and animation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

``page.add(widget)`` inserts a widget on the base layer. Each call to ``page.layer()`` creates a layer above the existing ones. Use ``layer.add(widget)`` and ``layer.visible`` to show or hide an overlay as a group. Widgets draw in insertion order within each layer. Overlap causes LPUI to recompose the affected area from bottom to top. Layers share the screen canvas. Each widget has fixed bounds and belongs to one page.

Use ``Canvas.image`` for local drawing. Its RGB565 buffer costs two bytes per pixel and clips drawing to the viewport. After editing, call ``invalidate((x, y, w, h))`` in local coordinates, or ``invalidate()`` for the entire canvas. ``ImageView(x, y, w, h, image, fit="contain", roi=None)`` borrows its source. Choose ``contain`` to preserve the complete image, ``cover`` for a centered crop, or ``stretch`` to fill both dimensions. Native ``Image.draw_image()`` performs scaling and blending.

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

``Screen.update()`` advances the visible page's tasks on the calling thread. ``Timer(interval_ms, callback)`` calls the callback at most once per update, skipping missed periods. ``Animation(start, end, duration_ms, callback)`` reports changed integer values. ``Animation.frames(images, interval_ms, callback)`` cycles through preloaded frames. Pause and resume with ``task.pause()`` and ``task.resume()``. Remove a task with ``page.unschedule(task)``. Completed one-shot tasks are removed automatically. To reuse one, call ``task.restart()`` and schedule it again.

Game and camera examples
~~~~~~~~~~~~~~~~~~~~~~~~

Run ``example/labplus/ui/z20_game.py`` on Z20. Press B to start, pause, resume or play again. Press A to change lanes, or to reset during a pause or after the round. Collect 30 stars before hitting three mines. The game requests a step every 40 ms. Its ``GameView`` clips sprites to the viewport, restoring both old and new positions in tile and sprite order. ``Sprite.move_to(x, y)`` uses local coordinates. Indexed sprites can supply RGB565 color and grayscale alpha palettes with 256 entries each. ``TileMap.set(row, column, index)`` changes one tile. ``Collision.rect(a, b)`` tests sprite bounds and ``Collision.circle(x1, y1, r1, x2, y2, r2)`` includes touching circles.

Run ``example/labplus/ui/camera_dashboard.py`` on the 480 × 854 Ledong Max with its camera and touchscreen. It combines a live window with an overlay, measured frame rate, recent samples, mirror and flip controls, pause and exit. Z20 has no onboard camera. The application owns sensor setup and shutdown. ``CameraView(16, 88, 448, 336, sensor.snapshot, interval=80)`` requests an RGB565 frame at most once per 80 ms and immediately scales it into a reusable 294 KiB buffer. Hiding the view or calling ``pause()`` stops capture requests. The cached view can still restore pixels under an overlay. ``resume()`` requests a new frame on the next visible update.

Table and CSV
~~~~~~~~~~~~~

``Table`` takes a non-empty rectangular grid of literal values. It stores strings and never evaluates formulas. Cell indices start at zero, so ``table.select(0, 0)`` selects A1 and ``table.value`` reads or edits it. Limits are 256 rows, 26 columns, 4096 cells total and 256 characters per cell. Pass open text streams to ``table.load_csv(stream)`` and ``table.write_csv(stream)``.

In the demo, tap A to advance a column, hold A to advance a row and tap B to edit. For integers, tap A to decrement or B to increment. For text, tap A to cycle characters, tap B to append and hold A to delete. Hold B to confirm. The screen displays Chinese, and the input choices include digits, uppercase English letters, a space, a period and a minus sign.

While browsing, hold B for the menu. Tap A to move and B to select. Import lists UTF-8 CSV files in the board root directory. The reader accepts up to 65535 characters excluding the optional BOM and pads missing trailing cells with empty strings. A successful import replaces the in-memory grid. To keep changes, export first. Each export creates a new UTF-8 file with a BOM and CRLF endings, numbered from ``/sheet001.csv`` through ``/sheet999.csv``. Both operations preserve field text. When opening the file in spreadsheet software, import columns with leading zeros or formula characters as text.

The display settings control row trends, key repeat and selection color. In the focus timer, A sets the duration or resets the timer and B starts or pauses it. Hold B to return to the menu.

Ledong Max LCD
------------------

The 2.95-inch ST7102 panel uses 480 × 854 pixels and a 30 MHz, 16-bit RGB565 output from the ESP32-S31. The panel itself uses RGB666 input mode. The 1071-line vertical period requires the ESP-IDF PARLIO VSYNC patch. The RGB data GPIO mapping must match the board wiring.

Ledong Max shared I²C
-------------------------

``machine.I2C(0)`` and ``machine.I2C(0, freq=100000)`` share the same hardware bus on GPIO24 (SCL) and GPIO25 (SDA). Address probes, register transfers and onboard audio, touch, camera and RFID drivers use 100 kHz. Requesting another frequency or pin mapping raises ``ValueError`` even on the first call. Board Manager retains a board reference across MicroPython soft resets. Each client releases only its own resources. I²C0 target mode and assigning its pins to another hardware I²C controller are rejected. The board's hardware I²C implementation does not support ``stop=False``. Do not drive these pins independently with ``SoftI2C`` or other interfaces.

.. code-block:: python

   from machine import I2C

   i2c = I2C(0, freq=100000)
   print([hex(address) for address in i2c.scan()])

MFRC522 readers
-------------------

Onboard and external readers use the same ``rfid.Reader`` driver. On boards that enable it, pass a configured hardware ``machine.I2C`` bus to ``reader = rfid.Reader(bus, address=0x2f)``. Adjust the 7-bit address for the module. Hold the reader out of hardware reset because the driver uses software reset. SPI and ``SoftI2C`` are unsupported. Call ``reader.uid()`` for the current UID as bytes or ``None`` when no card is detected. Wallet methods take the same arguments as the onboard functions below. Call ``reader.deinit()`` when done.

The Ledong Max onboard reader uses I²C0 (SCL GPIO24, SDA GPIO25) at ``0x2f``. Use ``mpython.rfid.uid()`` or the onboard functions below. Connect an external module with the same address to another bus such as a free I²C1. Check the pin map for your board.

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

Offline RFID wallet
~~~~~~~~~~~~~~~~~~~

Use a dedicated, initially all-zero data block on a MIFARE Classic 1K or 4K card. The wallet supports blocks 4–62 outside sector trailers. Supply the currently selected card UID, the same block number on each reader and the six-byte key for that sector. The optional final argument selects Key B when true. Key A is the default.

``rfid.wallet_open(uid, block, key, initial_balance)`` initializes an unused block. Once opened, call ``rfid.wallet_balance(uid, block, key)``, ``rfid.wallet_recharge(uid, block, key, amount)`` or ``rfid.wallet_debit(uid, block, key, amount)``. These methods return the balance in integer units. Balances range from 0 to 2147483647. Recharge and debit require a positive amount. A debit above the balance raises ``ValueError``.

The firmware includes an interactive example. Run it from the MicroPython REPL with the sector key of a dedicated test card. The key below is for a factory-default test card. Choose balance, open, recharge or debit and present the card when prompted. Use ``q`` or Ctrl+C to exit.

.. code-block:: python

   import rfid_wallet_demo
   rfid_wallet_demo.run(bytes.fromhex("FFFFFFFFFFFF"), block=4)

Direct authenticated block writes are verified by reading the complete value block back. If the card moves away or the write cannot be verified, read the balance before retrying a recharge or debit. The card holds the balance only. This API provides no transaction history, replay protection or recovery from a damaged value block. Use separate test cards and application-managed keys for non-monetary offline credits.

Shared audio module
--------------------

Boards that enable ``audio`` share playback, recording and loudness APIs. Applications do not select a codec or assign bus pins. Board Manager creates the ``audio_dac`` and ``audio_adc`` devices defined in ``bmgr/board_devices.yaml`` using the buses and pins in ``bmgr/board_peripherals.yaml``. Ledong Max uses the ES8389 driver for its ES8390 and requests 36 dB of microphone gain.

Call ``audio.init('play')`` or ``audio.init('record')``, then use ``audio.write(buffer)`` for playback or ``audio.readinto(buffer)`` for recording. Samples are interleaved stereo signed 16-bit little-endian PCM at 16 kHz; buffers must contain a whole number of four-byte frames. Playback volume is set with ``audio.volume(0..100)``. Call ``audio.deinit()`` before switching modes; soft reset also releases audio resources.

``audio.record(file_name, record_time=5, bits_per_sample=16, channels=1, sampleRate=16000)`` records WAV or Ogg/Opus according to the filename extension, replacing an existing file. Capture supports 16-bit samples at 16 kHz with one or two channels. The final Opus packet is padded with silence if necessary. A failed recording can leave a partial file. ``audio.recorder_init()`` and ``audio.recorder_deinit()`` keep the recording device open across calls.

The unified recording example is ``example/06-Peripherals/09-Audio/record.py``; change its filename to select ``.wav``, ``.ogg`` or ``.opus``. The internal ``_audio_codec`` module supplies the Opus encoder and Ogg muxer and is not needed in application code.

Call ``audio.player_init()`` before ``audio.play(source)``. GMF plays local paths, file URIs and HTTP(S) URLs in the background. PCM WAV, MP3 decoding and Ogg/Opus are supported; use either ``.ogg`` or ``.opus`` for Ogg/Opus sources, including URLs with a query or fragment. Use ``pause()``, ``resume()``, ``stop()`` and ``player_status()`` to control playback. HTTPS requires a valid server certificate and a correctly set device clock. Playback owns the audio device until it finishes. Local playback holds the storage I/O barrier, so finish playback before handing storage to a host writer. See ``example/06-Peripherals/09-Audio/play.py`` for local playback and ``network_play.py`` in the same directory for Wi-Fi connection and network playback.

On Ledong Max with the ES8389-compatible driver, normal completion and ``audio.stop()`` release the playback task and file. Tracks started within 15 seconds reuse the I²S transmit channel. After 15 seconds of inactivity the player closes TX, retains the codec object and reopens TX on the next playback. This does not guarantee a low-power codec state. Pausing playback does not start the idle timer.

When playback is no longer needed, call ``audio.stop()`` followed by ``audio.player_deinit()`` to fully release the idle output. Switching to recording or performing a soft reset also releases it. Recording and raw PCM retain their own cleanup APIs.

Speech recognition, synthesis and Xiaozhi are optional. The following model and partition instructions apply to the standard Ledong Max configuration.

Ledong Max uses a 16 MiB Flash with the application at ``0x10000`` (size ``0x87D000``) and FAT at ``0x88D000`` (size ``0x773000``). Speech and vision models share the filesystem. Firmware installation does not install models.

For a Ledong Max fitted with 32 MiB Flash, use a separate empty build directory and pass ``-DESP_VISION_LEDONG_FLASH_32MB=ON`` before the ``build`` action in ``idf.py``. The application partition and FAT offset stay unchanged. FAT grows to ``0x1773000``. Install the bootloader, partition table and application together on a new chip. Back up files before changing layouts. An application-only update cannot expand an existing filesystem.

.. warning::

   The FAT start address has changed. Back up files before using a matching full ``flash`` to install the bootloader, partition table and application. An application-only flash cannot migrate the layout. Initialization destroys data and requires consent. See :doc:`../storage/index`. Never write models at the old raw offsets.

Set ``ESP_SR_DIR`` to the ESP-SR 2.6.0 component and ``PORT`` to the USB OTG serial port. Run only the commands needed for your models. Recognition uses ``srmodels.bin``. Synthesis uses ``esp_tts_voice_data_xiaole.dat``. A spoken wake response needs both. The packer requires a new output file.

.. code-block:: sh

   esp-vision-device files mkdir /flash/models --recursive --port "$PORT"
   python tools/audio/pack_sr_models.py "$ESP_SR_DIR" "$ESP_VISION_WORK_DIR/srmodels.bin"
   esp-vision-device files write /flash/models/srmodels.bin --file "$ESP_VISION_WORK_DIR/srmodels.bin" --port "$PORT"
   esp-vision-device files write /flash/models/esp_tts_voice_data_xiaole.dat --file "$ESP_SR_DIR/esp-tts/esp_tts_chinese/esp_tts_voice_data_xiaole.dat" --port "$PORT"

Initialization loads the file into PSRAM and verifies its size and SHA-256. Missing or invalid files raise ``OSError``. Insufficient memory raises ``MemoryError``. Recognition uses 2,972,489 bytes plus workspace until ``audio.sr.deinit()``. For offline Chinese synthesis call ``audio.tts.model_init()`` then ``audio.tts.generate(text)``. Background synthesis holds the audio device until completion. Voice data occupies 2,938,039 bytes until soft reset or recognition initialization. With a spoken wake response, initialization synthesizes it once and retains only the response PCM during recognition. Starting synthesis after recognition reloads the voice file. Soft reset after replacing a cached voice file.

For offline wake-word and Chinese command recognition, ``audio.sr.init(wakeup_word=None, timeout=6000)`` starts recognition using the "Hi ESP" wake word. An optional Chinese ``wakeup_word`` is spoken as the wake-up response and requires the voice data above. Add pinyin commands with ``sr.add(id, text)`` and activate them with ``sr.update()``; ``sr.get_latest_id()`` returns and clears the latest ID, and ``sr.set_callback(id, callback)`` registers a callback. ``sr.trigger_wakeup()`` starts listening without a wake word, and ``sr.deinit()`` releases the microphone. Recognition holds the audio device. With a spoken response, it keeps the microphone and speaker channels open and starts command detection after the response.

Ledong Max motion and pressure
----------------------------------

On Ledong MAX with SC7U22 (I²C0 address 0x18), unpack ``mpython.imu.read()`` into ``ax, ay, az, gx, gy, gz`` in m/s² and degrees/s. The previous seventh temperature field is absent. The default ranges are ±4 g and ±250 degrees/s. ``mpython.barometer.read()`` returns temperature (°C) and pressure (Pa). A separate SPL06 can use address 0x76 or 0x77.

Ledong Max mpython facade
-----------------------------

Ledong Max has no onboard SD card. Its firmware disables SD card initialization; use the internal Flash filesystem at ``/`` or ``/flash``. See ``example/06-Peripherals/00-Storage/flash.py`` for a file example. The shared SD card example requires a board with supported SD hardware.

The frozen ``mpython`` module lazily creates sensor and controller instances on ``mpython.i2c()``. The former standalone ``imu``, ``barometer``, ``magnetometer``, ``light`` and ``shield`` modules have been removed. Use the board objects below for onboard hardware. Initialize a separate driver only for a distinct device. The RFID reader initializes on first use. Initialization and I/O errors propagate to the caller.

Reference-style ``motion``, ``accelerometer``, ``gyroscope``, ``magnetic`` and ``light`` objects are initialized on first use and share the existing board drivers and Board Manager I²C0; ``MOTION``, ``Magnetic`` and ``LTR_308ALS`` are also available as classes. Accelerometer axes use g, gyroscope axes use degrees/s, and magnetic axes and field strength use mG with the reference's axis signs. Accelerometer and gyroscope range changes also update the shared driver's conversion state. Their ``set_offset()`` persists requested offsets to NVS; ``magnetic.calibrate()`` displays two instructions and measures for 15 seconds per step, storing offsets in memory. The legacy methods ``get_fw_version()``, ``set_resolution()``, ``set_ODR()``, ``wom_config()`` and ``irq()`` raise ``NotImplementedError``. ``LTR_308ALS(i2c_bus=None, gain=1)`` defaults to board I²C0, with gain indices 0–4 corresponding to 1×, 3×, 6×, 9× and 18×; release the existing light instance before selecting a different gain. Individual sensor, RFID and button examples are in ``example/06-Peripherals/Sensors/``.

``mpython.i2c()`` returns the shared I²C0 bus. ``mpython.deinit()`` releases the board controller, sensors and RFID reader. Applications manage the display, Wi-Fi and external GPIOs separately.

``mpython.uuid()`` returns the chip's factory MAC from ``machine.unique_id()`` as a 12-character uppercase hexadecimal string without separators, for example ``"A1B2C3D4E5F6"``. It is a hardware identifier, not a randomly generated UUID.

Shared Python drivers in ``modules/labplus/`` take a caller-owned ``machine.I2C`` or ``machine.SoftI2C`` instance as their first argument. They do not configure pins or release the bus. Choose free pins using the target board pin map. The board objects share I²C0 with native components such as RFID through Board Manager.

Use ``network.WLAN(network.STA_IF)`` to join a network or ``network.WLAN(network.AP_IF)`` for an access point. Check ``sta.isconnected()`` for connection status. If clock synchronization is needed, call ``ntptime.settime()`` after connecting and handle failures separately. See ``example/06-Peripherals/08-WiFi/``.

Draw on an ``image.Image`` and call ``write(img)`` on a ``display.Display`` instance to refresh the screen. Use ``img.draw_string_utf8()`` for Chinese text. Use ``img.bytearray()`` for direct pixel buffer access. See :doc:`labplus`.

On Ledong Max, ``image.load(source, background=0)`` reads a non-interlaced 8-bit PNG or baseline JPEG from a path or byte buffer and returns an RGB565 ``image.Image``. PNG alpha blends with the RGB565 background color, which defaults to black. Convert progressive JPEGs to baseline before use. Encoded data is limited to 2 MiB, the longest side to 854 pixels and the pixel count to 480 × 854. Prepare images at display size to reduce decoding memory.

.. code-block:: python

   import display
   import image

   img = image.load("/flash/photo.png", background=0xffff)
   lcd = display.Display()
   try:
       lcd.write(img)
   finally:
       lcd.deinit()

The standalone examples under ``example/06-Peripherals/01-Display/`` cover the display interfaces:

* ``image_drawing.py`` introduces drawing and Chinese text.
* ``image_shapes.py`` draws pixels, lines, rectangles, circles, triangles, ellipses and polygons in different colors.
* ``image_text.py`` demonstrates ASCII, Chinese text and wrapping.
* ``image_overlay.py`` demonstrates transparent overlays, binary images and PNG decoding from memory.
* ``image_decode.py`` tries ``/flash/photo.jpg`` and then ``/flash/photo.png``. If both files are missing, it displays a built-in four-color PNG.
* ``image_scroll.py`` scrolls an image and clears the exposed area.
* ``display_backlight.py`` reads screen dimensions, clears the screen, displays an image and adjusts the backlight.
* ``display_lifecycle.py`` creates and releases a ``display.Display``.

``mpython.numberMap(x, a, b, c, d)`` maps [a, b] linearly to [c, d], including extrapolation and reversed intervals. Equal input endpoints raise ``ZeroDivisionError``. Both ``mpython.i2c.scan()`` and ``mpython.i2c().scan()`` use board I²C0. Pass ``i2c()`` to code requiring a native bus object.

``servo.Servo(0)`` uses connector P0. P0–P4 and P6 are available. The default is 50 Hz. Call ``write_angle(90)`` to start position pulses. The default angle is clamped to 0–180° for 750–2250 µs pulses. Set ``min_us`` and ``max_us`` for your servo and call ``deinit()`` when finished.

``hcsr04.HCSR04(42, 43)`` takes distinct raw trigger and echo GPIOs from GPIO42–47. Use a 3.3 V compatible echo signal. Each call to ``distance_mm()`` or ``distance_cm()`` takes a new measurement and raises ``OSError`` on timeout (default 30000 µs). Run this example separately from the servo example because both use P0.

On import, ``button_a`` configures the BOOT button on GPIO61 as a pull-up input, with a low level indicating a press. ``Button(pin_num, reverse=False)`` supports other GPIOs; ``reverse=True`` makes a high level indicate a press. ``is_pressed()`` reads the current pressed state, ``value()`` reads the raw level, and ``status()`` returns 1 when the raw level is low. ``was_pressed()`` returns and clears the press flag; ``get_presses()`` returns and clears the press count, which is capped at 100. After 10 ms debouncing, presses and releases schedule the respective ``event_pressed`` and ``event_released`` callbacks with the underlying ``machine.Pin`` as their argument; events are subject to the MicroPython scheduler queue capacity. ``irq()`` forwards to the underlying pin; setting a new handler replaces the internal handler and stops button events and counts from updating.

.. code-block:: python

   from mpython import button_a

   button_a.event_pressed = lambda pin: print("pressed", pin.value())
   button_a.event_released = lambda pin: print("released", pin.value())
   print("pressed now:", button_a.is_pressed())
   print("press count:", button_a.get_presses())

On Ledong Max, P0, P1, P2, P3, P4 and P6 map to GPIO42–47 in order. P5 is button A. P19 and P20 are shared I²C0 SCL and SDA. P7–P18 are unconnected. Consult the selected board's ``mpython.PIN_MAP`` for other boards. Integers always refer to native GPIOs. Pass the resolved GPIO to the driver.

This board's ``machine.ADC`` uses fixed 0 dB attenuation. ``read_uv()`` returns calibrated microvolts. ``read()`` and ``read_u16()`` scale 0–2000 mV to 0–4095 and 0–65535 respectively, clipping out-of-range readings. Calibration and read failures raise exceptions. Check electrical limits before wiring.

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
       print("Motion:", mpython.imu.read())
       print("Magnetic field (uT):", mpython.magnetometer.read())
       print("Light (lux):", mpython.light.read())
       print("Temperature and pressure:", mpython.barometer.read())
       print("RFID UID:", mpython.rfid.uid())
       print("Wi-Fi connected:", network.WLAN(network.STA_IF).isconnected())
   finally:
       mpython.deinit()

Each board selects frozen Python modules in ``boards/<BOARD>/manifest.py``: ``freeze()`` compiles local modules into firmware, ``include()`` includes another manifest, and ``require()`` resolves a MicroPython library package. C modules are registered separately through board configuration and ``micropython.cmake``. A module frozen for one board is not automatically available on other boards.

Ledong Max magnetic and light sensors
-----------------------------------------

``mpython.magnetometer.read()`` returns sensor-axis ``(x, y, z)`` in µT without calibration. ``mpython.light.read()`` returns estimated lux and ``mpython.light.read_raw()`` returns the ADC count. The shared classes are ``mmc5603.MMC5603(bus, address=0x30)`` and ``ltr308.LTR308(bus, gain=1, address=0x53)``. The latter returns ``(lux, raw)`` from one ``read()``. Its default gain is 3×. A cover may require optical correction.

Ledong Max battery and motors
---------------------------------

The STM8 at ``0x11`` provides battery, motor and power control. The shared class ``stm8.STM8(bus, address=0x11)`` exposes ``battery_mv()``, ``set_motor(motor, speed)``, ``power_off()`` and ``deinit()``. Select motor 1 or 2 and integer speed -100 to 100. Zero stops it. Use ``deinit()`` in a ``finally`` block. On Ledong Max, soft reset also attempts to stop motors commanded through this driver. A bus failure can prevent a stop command from reaching the controller.

Use ``mpython.battery.voltage()`` in millivolts, ``mpython.motor.set_speed(number, speed)`` and ``mpython.power_off()`` on this board. They share one controller. ``mpython.deinit()`` stops motors controlled by this instance. Errors can be retried. See ``example/06-Peripherals/Sensors/battery.py`` and ``example/06-Peripherals/02-Servo/dc_motor.py``.

WebREPL and EV-MUX Network Control
----------------------------------

Traditional MicroPython WebREPL is not supported by the current ESP-VISION EV-MUX runtime, including ESP-IDF v5.5.6 builds. Some builds enable WebSocket and the internal ``_webrepl`` component. The upstream ``webrepl`` Python service is absent from some board profiles, including ESP32_P4X_EYE; ESP32_S3_EYE includes it in its manifest. Neither its presence nor the compile flags establish terminal or file-transfer compatibility with EV-MUX.

EV-MUX routes Python input, output and files through one authorized owner, with link, lease and VM-epoch checks. A traditional WebREPL ``dupterm`` service does not implement this ownership contract. Adding its Python package or mirroring raw terminal bytes is not a supported workaround. Use :doc:`../device-core/api` with a TCP transport for network control. The retained ``example/07-Network/00-WebREPL/webrepl.py`` entry exits with this explanation before changing Wi-Fi or opening a listener.

.. toctree::
   :maxdepth: 1

   labplus
   labplus-wiki
