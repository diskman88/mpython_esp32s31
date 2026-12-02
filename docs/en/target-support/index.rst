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

Ledong Max S31 motion and pressure
----------------------------------

The board-specific ``imu`` and ``barometer`` modules use the shared hardware I²C bus. ``imu.init()`` defaults to address ``0x6b`` and ``barometer.init()`` to ``0x76``; pass the other sensor-supported 7-bit address as an optional positional argument if required. ``imu.read()`` returns ``(ax, ay, az, gx, gy, gz, temperature)`` in m/s², degrees/s, and °C. The sensor coordinate axes are not remapped. ``barometer.read()`` returns ``(temperature, pressure)`` in °C and Pa. Each module has ``deinit()``; soft reset also releases its bus reference.

Ledong Max S31 magnetic and light sensors
-----------------------------------------

The board-specific ``magnetometer`` module reads the MMC5603 at I²C address ``0x30``. After ``magnetometer.init()``, ``magnetometer.read()`` returns sensor-axis ``(x, y, z)`` magnetic field in µT. No calibration or axis remapping is applied. The ``light`` module reads the LTR-308ALS at ``0x53``; after ``light.init()``, ``light.read()`` returns ``(estimated_lux, raw_adc)`` using 3× gain and 100 ms integration. The lux estimate assumes a clear optical path; a cover may require correction. Both modules provide ``deinit()`` and release their shared bus reference on soft reset.

Ledong Max S31 battery and motors
---------------------------------

The board-specific ``shield`` module uses the shared I²C bus to communicate with the STM8 controller at address ``0x11``. Call ``shield.init()`` before use. ``shield.battery_mv()`` returns the controller's unmodified battery voltage in millivolts. ``shield.set_motor(motor, speed)`` accepts motor 1 or 2 and an integer speed from -100 to 100; negative speeds use signed 8-bit encoding and zero stops the motor. ``shield.power_off()`` requests system power-off. ``shield.deinit()`` stops motors commanded by this module and releases the bus reference; soft reset also requests a stop. I²C errors are reported by the API and do not guarantee that a stop command reached the controller.

WebREPL and EV-MUX Network Control
----------------------------------

Traditional MicroPython WebREPL is not supported by the current ESP-VISION EV-MUX runtime, including ESP-IDF v5.5.6 builds. Some builds enable WebSocket and the internal ``_webrepl`` component. The upstream ``webrepl`` Python service is absent from some board profiles, including ESP32_P4X_EYE; ESP32_S3_EYE includes it in its manifest. Neither its presence nor the compile flags establish terminal or file-transfer compatibility with EV-MUX.

EV-MUX routes Python input, output and files through one authorized owner, with link, lease and VM-epoch checks. A traditional WebREPL ``dupterm`` service does not implement this ownership contract. Adding its Python package or mirroring raw terminal bytes is not a supported workaround. Use :doc:`../device-core/api` with a TCP transport for network control. The retained ``example/07-Network/00-WebREPL/webrepl.py`` entry exits with this explanation before changing Wi-Fi or opening a listener.
