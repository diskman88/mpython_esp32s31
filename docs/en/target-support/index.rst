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

The current board headers disable Bluetooth and ESP-NOW; the S31 board additionally disables ``machine.ADC`` and ``machine.ADCBlock``. A board must still provide suitable networking hardware and firmware configuration before ``network.WLAN`` can connect.

Because these conditions are not determined solely by the chip, the chip selector filters the ESP-VISION API reference but does not represent a complete standard MicroPython module manifest. Build-environment compatibility details are maintained in the project README.

The chip documentation describes the defaults shared by the current board profiles. A custom board or modified build option can therefore differ from the published chip page. When that happens, the firmware configuration is authoritative.

Ledong Max S31 LCD
------------------

The 2.95-inch ST7102 panel uses 480 × 854 pixels and a 30 MHz, 16-bit RGB565 output from the ESP32-S31. The panel itself uses RGB666 input mode. The 1071-line vertical period requires the ESP-IDF PARLIO VSYNC patch. The RGB data GPIO mapping must match the board wiring.

Ledong Max S31 shared I²C
-------------------------

``machine.I2C(0, freq=100000)`` uses the board-managed hardware I²C0 bus on SCL GPIO24 and SDA GPIO25. It shares the bus with board drivers and does not directly reinitialize or delete the controller. The first constructor selects the Python device frequency for that VM; repeated constructors reuse it and reject a different frequency or pin mapping. A soft reset releases Python's device and board-manager reference; Board Manager controls the physical bus lifetime. I²C0 target mode and assigning its pins to another hardware I²C controller are rejected. ``stop=False`` is unsupported by this board's hardware I²C implementation. Do not drive these pins with ``SoftI2C`` or independently configure them while the board bus is in use.

.. code-block:: python

   from machine import I2C

   i2c = I2C(0, freq=100000)
   print([hex(address) for address in i2c.scan()])

Ledong Max S31 RFID
-------------------

``LABPLUS_LEDONG_MAX_S31`` provides the board-specific ``rfid`` module for an MFRC522 at 7-bit I²C address ``0x2f``. It shares the Board Manager hardware I²C bus (SCL GPIO24, SDA GPIO25) with other board devices. The driver uses software reset, so the reader must be held out of hardware reset. ``rfid.uid()`` returns the current card UID as bytes, or ``None`` when no card is detected. The wallet API accesses a dedicated card data block.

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

Ledong Max S31 audio
--------------------

The board-specific ``audio`` module controls the ES8390 through the ES8389 codec driver. Call ``audio.init('play')`` or ``audio.init('record')``, then use ``audio.write(buffer)`` for playback or ``audio.readinto(buffer)`` for recording. Samples are interleaved stereo signed 16-bit little-endian PCM at 16 kHz; buffers must contain a whole number of four-byte frames. Playback volume is set with ``audio.volume(0..100)``. Call ``audio.deinit()`` before switching modes; soft reset also releases audio resources. The configured microphone PGA gain is 36.5 dB.

``audio.record(file_name, record_time=5, bits_per_sample=16, channels=1, sampleRate=16000)`` records WAV or Ogg/Opus according to the filename extension, replacing an existing file. Capture supports 16-bit samples at 16 kHz with one or two channels. The final Opus packet is padded with silence if necessary. A failed recording can leave a partial file. ``audio.recorder_init()`` and ``audio.recorder_deinit()`` keep the recording device open across calls.

The unified recording example is ``example/06-Peripherals/09-Audio/record.py``; change its filename to select ``.wav``, ``.ogg`` or ``.opus``. The internal ``_audio_codec`` module supplies the Opus encoder and Ogg muxer and is not needed in application code.

Call ``audio.player_init()`` before ``audio.play(source)``. GMF plays local paths, file URIs and HTTP(S) URLs in the background. PCM WAV, MP3 decoding and Ogg/Opus are supported; use either ``.ogg`` or ``.opus`` for Ogg/Opus sources, including URLs with a query or fragment. Use ``pause()``, ``resume()``, ``stop()`` and ``player_status()`` to control playback. HTTPS requires a valid server certificate and a correctly set device clock. Playback owns the audio device until it finishes. Local playback holds the storage I/O barrier, so finish playback before handing storage to a host writer. See ``example/06-Peripherals/09-Audio/play.py`` for local playback and ``network_play.py`` in the same directory for Wi-Fi connection and network playback.

Ledong Max S31 uses a 16 MiB Flash with the application at ``0x10000`` (size ``0x87D000``) and FAT at ``0x88D000`` (size ``0x773000``). Speech and vision models share the filesystem. Firmware installation does not install models.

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

Ledong Max S31 motion and pressure
----------------------------------

The board-specific ``imu`` and ``barometer`` modules use the shared hardware I²C bus. ``imu.init()`` defaults to address ``0x6b`` and ``barometer.init()`` to ``0x76``; pass the other sensor-supported 7-bit address as an optional positional argument if required. ``imu.read()`` returns ``(ax, ay, az, gx, gy, gz, temperature)`` in m/s², degrees/s, and °C. The sensor coordinate axes are not remapped. ``barometer.read()`` returns ``(temperature, pressure)`` in °C and Pa. Each module has ``deinit()``; soft reset also releases its bus reference.

Ledong Max S31 mpython facade
-----------------------------

Ledong Max S31 has no onboard SD card. Its firmware disables SD card initialization; use the internal Flash filesystem at ``/`` or ``/flash``. See ``example/06-Peripherals/00-Storage/flash.py`` for a file example. The shared SD card example requires a board with supported SD hardware.

The board manifest freezes the board-specific ``mpython`` module into firmware. Its ``imu``, ``magnetometer``, ``light`` and ``barometer`` objects initialize their native drivers on the first ``read()``; ``rfid.uid()`` and wallet methods initialize the reader on first use. Initialization and I/O errors propagate to the caller. ``imu``, ``magnetometer`` and ``barometer`` use the native modules' return values and units; ``mpython.light.read()`` returns lux as a single value and ``read_raw()`` returns the ADC count. The facade owns only drivers it initialized: avoid independently initializing or deinitializing the same driver while using it.

Reference-style ``motion``, ``accelerometer``, ``gyroscope``, ``magnetic`` and ``light`` objects are initialized on first use and share the existing board drivers and Board Manager I²C0; ``MOTION``, ``Magnetic`` and ``LTR_308ALS`` are also available as classes. Accelerometer axes use g, gyroscope axes use degrees/s, and magnetic axes and field strength use mG with the reference's axis signs. Accelerometer and gyroscope range/ODR changes also update the native driver's conversion state. Their ``set_offset()`` persists requested offsets to NVS; ``magnetic.calibrate()`` displays two instructions and measures for 15 seconds per step, storing offsets in memory. The QMI8658 interrupt is not connected, so ``wom_config()`` and ``irq()`` raise ``NotImplementedError``. ``LTR_308ALS(i2c_bus=None, gain=1)`` accepts only board I²C0, with gain indices 0–4 corresponding to 1×, 3×, 6×, 9× and 18×; release the existing light instance before selecting a different gain. Individual sensor, RFID and button examples are in ``example/06-Peripherals/Sensors/``.

``mpython.screen()`` opens the existing display on first use; call ``mpython.screen_deinit()`` when finished. The display cannot be used while ``lvgl_port`` owns it. ``mpython.i2c()`` returns the shared board I²C0 interface. ``mpython.deinit()`` releases the facade's board controller, sensors, RFID reader and display, but does not disconnect Wi-Fi or release GPIO/I²C objects or the onboard button.

``mpython.uuid()`` returns the chip's factory MAC from ``machine.unique_id()`` as a 12-character uppercase hexadecimal string without separators, for example ``"A1B2C3D4E5F6"``. It is a hardware identifier, not a randomly generated UUID.

Python drivers that need register access obtain I²C0 through ``i2c()`` themselves. The native sensor, RFID and controller drivers independently reference the same Board Manager bus, without creating or reconfiguring another hardware bus. The optional ``i2c_bus`` argument of ``LTR_308ALS`` is retained for reference-project compatibility and checked against board I²C0; its native driver communicates through the Board Manager handle.

``wifi()`` creates a manager with the shared ``sta`` and ``ap`` WLAN interfaces. ``connectWiFi(ssid, password, timeout=10000)`` activates STA and waits up to ``timeout`` milliseconds for an IP connection; on timeout it attempts to cancel the connection and raises ``OSError``. Like the reference implementation, a successful connection then attempts to synchronize the RTC in UTC via ``time.windows.com``; NTP retries may extend the call beyond the connection timeout, and NTP failure does not disconnect Wi-Fi. ``disconnectWiFi()`` disconnects and disables STA. ``enable_APWiFi(essid, password=b'', channel=10)`` starts an open AP without a password or a WPA/WPA2 AP with an 8–63 byte password; ``disable_APWiFi()`` stops it. STA and AP share the radio and the background network service, so these actions affect existing network connections. ``try_connect_wifi(manager, ssid, password, times)`` retries connection failures, and ``sync_ntp(utc=8, host='ntp1.aliyun.com', max_retries=5, retry_delay=1)`` sets the RTC with the specified UTC offset in hours and returns a success boolean. Examples are in ``example/06-Peripherals/08-WiFi/``.

``mpython.screen`` also provides the mPython-style ``TFT_displayer`` interface, initialized on first use. It shares one RGB565 buffer between ``framebuf.FrameBuffer`` drawing and ``image.Image``; draw into the buffer and call ``show()`` to update the LCD. The buffer uses the display's actual dimensions and is released when the display object is collected. ``DispChar``/``dispChar`` use the built-in 22-pixel Chinese font without starting LVGL; ``DispChar_font`` accepts horizontal, MSB-first font-to-py glyphs. ``draw_image`` accepts an ``image.Image`` or supported image path, and ``bitmap`` accepts packed RGB565 pixels. ``decode_png`` returns ``(width, height, rgb565_buffer)`` for non-interlaced, 8-bit grayscale, RGB, indexed, grayscale-alpha or RGBA PNGs no larger than the display; fully transparent pixels use the background color and other alpha values are treated as opaque. ``decode_png_internal(id)`` decodes reference icons 0–73 and returns the same tuple, or ``None`` for an unknown ID. The UTF-8 font's wrap and glyph metrics follow ``image.draw_string_utf8``, which differs from the reference board's 24-pixel font.

Only one ``TFT_displayer`` may own the display at a time. ``screen_deinit()`` or ``screen.deinit()`` releases the LCD; existing buffer references may still occupy memory until collected. The callable ``screen(backlight=...)`` remains available for applications using the native display interface.

The standalone examples under ``example/06-Peripherals/01-Display/`` cover the display interfaces:

* ``tft_drawing.py``: a short introduction to drawing and Chinese text.
* ``tft_shapes.py``: pixels, lines, rectangles, circles, triangles, ellipses, polygons and colors.
* ``tft_text.py``: ASCII, Chinese, wrapping and a small custom font.
* ``tft_images.py`` and ``tft_icons.py``: framebuffers, blitting, bitmaps, images, PNG and built-in icons.
* ``tft_scroll.py``: scrolling the framebuffer.
* ``tft_backlight.py``: native display dimensions, clearing, image output and backlight control.
* ``tft_manual.py``: explicitly creating and releasing a ``TFT_displayer``.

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

``MPythonPin`` accepts P numbers: P0–P4 and P6 map to GPIO42–47 respectively, and support ``PinMode.IN``, ``OUT``, ``OUT_DRAIN``, ``PWM`` and ``ANALOG``. P7–P18 map to -1 and have no GPIO; P5 is ``button_a`` and P19/P20 are the shared onboard I²C bus, so ``MPythonPin`` does not reconfigure them. Digital input uses ``read_digital()`` and ``irq()``, digital output uses ``write_digital(value)``, and PWM uses ``write_analog(duty, freq=1000)`` (duty 0–1023). Call ``deinit()`` after using PWM to release its channel. Only one object or peripheral should manage a P pin at a time.

The S31 ADC supports 0 dB attenuation only, with an approximately -2 V to 2 V single-ended range; observe the chip and circuit electrical limits when connecting peripherals. ``read_analog_mv()`` returns the chip-calibrated value in millivolts; ``read_analog()`` maps 0–2000 mV linearly to 0–4095 and clips values outside that range, so it is not identical to the reference board's raw ADC reading. Calibration and hardware read failures raise exceptions.

.. code-block:: python

   from mpython import MPythonPin, PinMode

   sensor = MPythonPin(0, PinMode.ANALOG)  # P0 / GPIO42
   print(sensor.read_analog_mv(), sensor.read_analog())
   sensor.deinit()

.. code-block:: python

   import mpython

   try:
       print("Motion:", mpython.imu.read())
       print("Magnetic field (uT):", mpython.magnetometer.read())
       print("Light (lux):", mpython.light.read())
       print("Temperature and pressure:", mpython.barometer.read())
       print("RFID UID:", mpython.rfid.uid())
       print("Wi-Fi connected:", mpython.wifi().sta.isconnected())
   finally:
       mpython.deinit()

Each board selects frozen Python modules in ``boards/<BOARD>/manifest.py``: ``freeze()`` compiles local modules into firmware, ``include()`` includes another manifest, and ``require()`` resolves a MicroPython library package. C modules are registered separately through board configuration and ``micropython.cmake``. A module frozen for one board is not automatically available on other boards.

Ledong Max S31 magnetic and light sensors
-----------------------------------------

The board-specific ``magnetometer`` module reads the MMC5603 at I²C address ``0x30``. After ``magnetometer.init()``, ``magnetometer.read()`` returns sensor-axis ``(x, y, z)`` magnetic field in µT. No calibration or axis remapping is applied. The ``light`` module reads the LTR-308ALS at ``0x53``; after ``light.init(1)``, ``light.read()`` returns ``(estimated_lux, raw_adc)`` using the selected gain index and 100 ms integration. The default index 1 selects 3× gain. The lux estimate assumes a clear optical path; a cover may require correction. Both modules provide ``deinit()`` and release their shared bus reference on soft reset.

Ledong Max S31 battery and motors
---------------------------------

The board-specific ``shield`` module uses the shared I²C bus to communicate with the STM8 controller at address ``0x11``. Call ``shield.init()`` before use. ``shield.battery_mv()`` returns the controller's unmodified battery voltage in millivolts. ``shield.set_motor(motor, speed)`` accepts motor 1 or 2 and an integer speed from -100 to 100; negative speeds use signed 8-bit encoding and zero stops the motor. ``shield.power_off()`` requests system power-off. ``shield.deinit()`` stops motors commanded by this module and releases the bus reference; soft reset also requests a stop. I²C errors are reported by the API and do not guarantee that a stop command reached the controller.

The ``mpython`` facade provides ``battery.voltage()`` in millivolts, ``motor.set_speed(number, speed)``, and ``power_off()`` using one lazily initialized controller. ``mpython.deinit()`` stops motors commanded through this controller and releases its bus reference; failures propagate and can be retried. Do not initialize or deinitialize the native ``shield`` module independently while the facade owns it. See ``example/06-Peripherals/Sensors/battery.py`` and ``example/06-Peripherals/02-Servo/dc_motor.py``.

WebREPL and EV-MUX Network Control
----------------------------------

Traditional MicroPython WebREPL is not supported by the current ESP-VISION EV-MUX runtime, including ESP-IDF v5.5.6 builds. Some builds enable WebSocket and the internal ``_webrepl`` component. The upstream ``webrepl`` Python service is absent from some board profiles, including ESP32_P4X_EYE; ESP32_S3_EYE includes it in its manifest. Neither its presence nor the compile flags establish terminal or file-transfer compatibility with EV-MUX.

EV-MUX routes Python input, output and files through one authorized owner, with link, lease and VM-epoch checks. A traditional WebREPL ``dupterm`` service does not implement this ownership contract. Adding its Python package or mirroring raw terminal bytes is not a supported workaround. Use :doc:`../device-core/api` with a TCP transport for network control. The retained ``example/07-Network/00-WebREPL/webrepl.py`` entry exits with this explanation before changing Wi-Fi or opening a listener.

.. toctree::
   :maxdepth: 1

   labplus
   labplus-wiki
