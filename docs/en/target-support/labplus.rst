Ledong Max S31 classroom extensions
===================================

:link_to_translation:`zh_CN:[中文]`

The Labplus Wiki groups API references by MicroPython, ESP-VISION, Labplus, third-party libraries and teaching libraries. Use ``machine`` or ``mpython`` for general programming and reserve ``educore`` for courses that require it. When build data is present, the full firmware API inventory lists static members and missing dependencies. Availability of upstream APIs varies by build.

These modules are frozen for ``LABPLUS_LEDONG_MAX_S31``. Import only what you need. Keep ESP-VISION startup and storage initialization intact. This example shows light and pressure readings and a QR code on the LCD for five seconds.

Power-on and hardware reset initialize the 480 × 854 LCD and show the embedded Ledong MAX splash before user scripts run. A default-size ``display.Display()`` reuses the framebuffer. The first draw or clear replaces the splash. The factory ``main.py`` switches to camera preview automatically. Use ``display.Display().deinit()`` to release an unused display. MicroPython soft resets skip the splash. Display errors do not block user scripts or the REPL.

Shared protocols and algorithms live in ``drivers/labplus/``. Each board selects drivers in ``manifest.py`` and supplies bus and pin adapters. Import the temperature and humidity sensor with ``from sht20 import SHT20``. Existing ``from bluebit import SHT20`` imports resolve to the same class. Use ``ultrasonic.Ultrasonic`` for the I²C module and ``hcsr04.HCSR04`` for trigger and echo GPIOs. Check the module variant, signal levels and power before wiring.

Use native ``machine.Pin`` GPIO numbers 42–47 for expansion IO. Use ``mpython.MPythonPin(42)`` for GPIO42. Replace old connector indices 0, 1, 2, 3, 4 and 6 with 42, 43, 44, 45, 46 and 47 respectively. Keep existing native GPIO calls unchanged.

Use ``labplus_io.DualAnalogInput(42, 43)`` to read channels in argument order. Verify left/right or X/Y wiring. Use ``AnalogInput`` for a single ADC channel and ``DigitalInput`` for switches. Converting raw ADC values (0–4095) to physical quantities requires calibration.

Use a ``with`` block or call ``deinit()`` for cleanup. Specify the active level for ``DigitalOutput``. Use ``PWMOutput`` only for active-high loads with an explicit frequency and a duty value of 0–1023. Output examples only define functions that keep outputs inactive.

.. code-block:: python

   import time
   import gui
   import mpython

   try:
       lux = mpython.light.read()
       hpa = mpython.barometer.read()[1] / 100
       text = "%.1f lx / %.1f hPa" % (lux, hpa)
       print(text)
       screen = mpython.screen
       screen.clear(0)
       screen.DispChar(text, 4, 4)
       gui.UI().qr_code(text, 4, 36, 4)
       screen.show()
       time.sleep(5)
   finally:
       mpython.deinit()

Pins and resources
------------------

Use ``educore`` only for courses or platforms that require EduCore. General examples use MicroPython and ``mpython``. In that teaching environment, ``educore.pin`` accepts GPIO42–47. GPIO61 is button A. GPIO24/25 are I²C0 SCL/SDA. Analog inputs use the board's calibrated 0–2 V range. Read onboard devices with ``button().status()``, ``accelerometer().X()`` (g) and ``compass().direction()`` from educore. External sound sensors and PWM speakers require a pin. Call ``deinit()`` on pins, servos and speakers when done.

Use ``mpython.screen``, ``audio`` and ``mpython.rfid``. There are no ``button_b``, ``music``, ``lcd`` or ``rfid.rfid_522`` aliases. Callers own UART baud rate, timeout and cleanup. Validate external drivers with the actual module, power supply and firmware.

On each new mPython driver session, the IMU waits 50 ms before the first read and the pressure sensor waits 260 ms at initialization. Subsequent reads reuse the session. An RC522 initialization or FIFO self-test failure raises ``OSError``. Only a working reader with no detected card returns ``None``. Check the reader type, address and reset state if initialization fails.

Compatibility and provenance
----------------------------

Reference APIs come from labplus-cn/labplus_mpython_esp32s3 ``feature/gmf`` (``a88e7ad0``). Paths omit the ``.py`` suffix. L takes precedence over C for overlapping files.

* B = ``port/boards/labplus_Ledong_v2/modules``
* M = ``port/modules``
* C = ``port/file_system/common``
* L = ``port/file_system/labplus_Ledong_v2``
* V = ``port/boards/labplus_for_xuejing/modules/v831``

Licenses refer to explicit reference file notices. A question mark means no file-level notice was identified. Those implementations were not copied. The star covers MIT notices in both BLE trees except ``application/beacon.py``, ``ble_advertising.py`` and ``ble_esp32s3.py``. Files outside those trees are excluded.

.. list-table::
   :header-rows: 1
   :widths: 27 13 60

   * - Reference
     - License
     - S31 interface and limits
   * - ``B/mpython``, ``B/servo``, ``C/Servo``, ``B/educore/_educore``
     - B/mpython, B/servo: MIT
     - Reuse the board drivers. ``mpython.i2c`` supports both direct methods and calls. ``numberMap``, PWM ``servo.Servo`` and the ``educore`` subset below use native GPIO numbers.
   * - ``mpython_i18n``
     - —
     - Absent in this branch. Local ``localized_text(zh, en)`` and ``print_i18n`` use ``firmware_language.IS_ENGLISH`` if present and default to Chinese.
   * - ``M/bluebit``, ``M/_dht``, ``M/neopixel``
     - MIT
     - I²C SHT20, AmbientLight, Ultrasonic, DelveBit and RFID scanning. Analog thresholds for gas, IR obstacles, water level and soil moisture. Use micropython-lib for DHT11, NeoPixel and DS18B20.
   * - ``M/hcsr04``
     - Apache-2.0
     - ``HCSR04`` takes raw GPIOs. ``educore.ultrasonic(trig=42, echo=43)`` takes native GPIO numbers. Omit both for Bluebit I²C ranging.
   * - ``M/apds9960``, ``M/paj7620``
     - ?
     - ``Gesture`` exposes RGBC, proximity and gesture FIFO decoding. ``PAJ7620`` needs a configured module or a vendor register sequence passed as ``profile``.
   * - ``M/max30102``, ``M/hrcalc``
     - ?
     - Call ``MAX30102.setup()``, read red and IR arrays with ``read_sequential()``, then ``shutdown()``. ``calc_hr_and_spo2(ir, red)`` accepts 25–1024 paired samples at 25 Hz. Classroom estimates only. Check both validity flags.
   * - ``M/ATGM336H_5N``, ``M/weather``
     - ?
     - ``GPS(uart)`` and ``BDS`` parse RMC with ``GNSS_Read()`` then ``GNSS_Parese()``. Use coordinates only on success. ``WEATHER(uart)`` reads Modbus rain, wind and environmental registers with CRC checks.
   * - ``M/pm25``, ``M/solar``, ``M/forece``
     - ?
     - ``PM25`` requires a calibrated analog divider, baseline and LED pin. ``SolarPanel`` uses I²C 0x12 for light and servos. ``Forece`` at 0x50 returns newtons and grams. ``educore.force`` uses DelveBit at 0x6f.
   * - ``M/mddrv8837``, ``M/ir_remote``, ``M/mfrc``
     - ?
     - Call ``MDDRV8837(i2c).begin()`` before motor commands. ``IRReceiver(gpio).scan()`` polls standard NEC. ``Rfid().get_serial_num()`` reads the onboard UID as a little-endian decimal string or returns ``None``. Use native ``rfid`` for wallet operations.
   * - ``M/xgo``, ``M/helloFly``
     - ?
     - ``XGO(uart)`` reads battery and firmware only. ``helloFly.pyLink_pack`` and ``unpack`` handle PyLink frames only.
   * - ``M/gui``, ``M/adafruit_miniqr``
     - MIT
     - ``gui.UI`` draws ``ProgressBar`` and byte-mode QR codes (versions 1–5, default L, up to 106 bytes in one segment). QR generation is independent of camera recognition.
   * - ``C/lv_gui``, ``L/lv_gui``, ``C/lv_oled``, ``L/lv_oled``, ``M/font/``
     - ?
     - Use ``lv_gui.CANVAS`` or ``lv_oled.oled`` with the shared RGB565 screen and existing font. Native ``LV_GUI`` and ``GUI_Widget`` labels and bars require experimental LVGL. No legacy bitmap fonts bundled.
   * - ``M/umqtt/simple``, ``M/umqtt/robust``, ``M/siot``
     - M/siot: MIT
     - Use the pinned micropython-lib clients. ``siot.iot`` adds literal topic callbacks for QoS 0/1. ``educore.mqttclient`` caches text messages.
   * - ``M/tinywebio``, ``L/tinywebio``
     - Unlicense
     - ``Server.route(path)`` registers exact GET handlers. ``start()`` binds 127.0.0.1:8888 by default. Each ``poll()`` blocks for one connection. Limit headers to 2048 bytes. Call ``stop()`` on exit.
   * - ``smart_home_mqtt``, ``smart_home_rules``, ``Aqara``
     - —
     - Absent in this branch. Local ``SmartHomeMQTT`` publishes registration, state and events under ``sh/v1/<key>``. Only registered local actions run. No inbound remote control or Aqara gateway client.
   * - ``M/mpython_ble/``, ``B/educore/mpython_ble/``, ``B/educore/_ble``, ``M/espnow``, ``M/radio``
     - MIT\*
     - BLE and ESP-NOW are disabled in the board configuration. These wrappers require native stacks, free heap during camera/audio use and a compatible peer. Wi-Fi alone does not provide the legacy APIs.
   * - ``C/lib/k210_ai/``, ``C/lib/k230_ai/``, ``B/educore/k230_ai/``, ``C/smartcamera_new``, ``C/smartcamera_k230``, ``B/educore/_smartcamera``, ``B/educore/_camera1956``, ``V/``
     - ?
     - ``camera_uart.CameraUART(uart, model)`` supports K210, K230 and V831 fixed binary packets (type 1). ``send(cmd, subtype, data)`` takes up to eight bytes. ``receive()`` returns a tuple or ``None`` pending more input. Checksum errors raise ``ValueError``. No string protocol, model management or S31 inference.
   * - ``M/ai_cloud``, ``M/xunfei``, ``L/xunfei_llm_api``
     - ?
     - No bundled cloud clients. Baidu uses OAuth over HTTPS, Xunfei uses signed WSS and the LLM example targets test HTTPS services. Use a trusted relay with certificate verification, synchronized time and short-lived credentials. Obtain consent before uploading audio or images.

Networking and local rules
--------------------------

Connect Wi-Fi first and supply the broker, port and credentials explicitly. MQTT defaults to plaintext. Use a certificate-verifying TLS context and matching port for sensitive data. Supply credentials at runtime and keep them out of examples, firmware and logs. Poll ``mqtt_check_msg()`` on the ``siot.MqttClient`` instance regularly and call ``disconnect()`` on exit. HTTP routes have no authentication. Keep the loopback binding.

Rules work offline. Call ``tick()`` in the main loop. A condition must stay true through debounce and fires once until it goes false again. Cooldown limits repeat triggers.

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
