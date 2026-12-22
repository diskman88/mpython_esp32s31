Ledong Max classroom extensions
===================================

:link_to_translation:`zh_CN:[中文]`

The Labplus Wiki groups API references by MicroPython, ESP-VISION, Labplus, third-party libraries and teaching libraries. Use ``machine`` or ``mpython`` for general programming. When build data is present, the full firmware API inventory lists static members and missing dependencies. Availability of upstream APIs varies by build.

Select the board, firmware version and profile in the Labplus catalog. The manual, Wiki and AI tools share example IDs. Ledong Max supports Bluetooth Low Energy via ``bluetooth.BLE`` and communication between devices on the same channel via ``espnow.ESPNow``. Check ``network.ble`` and ``network.espnow`` on earlier builds. Verify peripherals, wiring and files before running an example.

Each board selects files and dependencies from ``modules/labplus/`` in its ``manifest.py``. Available modules can vary by board. Import them by their original names. The ``mpython`` module handles calibration and unit conversions for onboard sensors.

These modules are frozen for ``LABPLUS_LEDONG_MAX_S31``. Import only what you need. Keep ESP-VISION startup and storage initialization intact. The light and pressure experiments use onboard sensors. Displaying a QR code also requires an LCD.

Power-on and hardware reset initialize the 480 × 854 LCD and show the embedded Ledong Max splash before user scripts run. A default-size ``display.Display()`` reuses the framebuffer. The first draw or clear replaces the splash. The factory ``main.py`` switches to camera preview automatically. Use ``display.Display().deinit()`` to release an unused display. MicroPython soft resets skip the splash. Display errors do not block user scripts or the REPL.

When LVGL and ``audio.play()`` run together, the GMF playback task needs a contiguous 24 KiB stack in internal RAM. The board defaults prefer PSRAM for ordinary allocations and reserve 64 KiB of internal RAM for tasks and drivers that require it. If task creation fails, check the largest free block in internal RAM. ``gc.mem_free()`` alone cannot tell you whether the stack will fit.

Each board selects shared drivers from ``modules/labplus/`` in its ``manifest.py``. For external I²C devices, obtain the shared bus once and pass it to each driver. Check the module variant, signal levels and power before wiring.

.. code-block:: python

   import mpython
   from sht20 import SHT20
   from ultrasonic import Ultrasonic

   bus = mpython.i2c()
   climate = SHT20(bus)
   distance = Ultrasonic(bus)

The ``bluebit`` imports refer to the same classes and also require the bus. Replace ``SHT20()`` with ``SHT20(bus)``. For DelveBit, pass the address first, as in ``DelveBit(0x6f, bus)``. Use ``hcsr04.HCSR04`` for trigger and echo GPIOs.

All three I²C0 sockets on Ledong Max share GPIO24 (SCL) and GPIO25 (SDA). Two SHT20 sensors share address 0x40, so connect the second to I²C1. This example assumes GPIO42 (SCL) and GPIO43 (SDA) are free. The GPIO and I²C0 connectors have different contact orders. Disconnect power, match each signal individually and check supply, ground, logic levels and pull-ups.

.. code-block:: python

   import machine
   import mpython
   from sht20 import SHT20

   bus0 = mpython.i2c()
   bus1 = machine.I2C(1, scl=machine.Pin(42), sda=machine.Pin(43), freq=100000)
   first = SHT20(bus0)
   second = SHT20(bus1)
   print(first.temperature(), second.temperature())

Alternatively, use GPIO44/45 or GPIO46/47 in SCL/SDA order. I²C1 supports one pair at a time. Devices with distinct addresses can share the same bus instance. Check the available controllers and pins again when changing boards.

With the first two sensors wired as in the example, use software I²C on free GPIO44/45 for a third sensor at the same address. Software I²C uses no hardware controller. It requires a separate open-drain pair with suitable pull-ups. Actual speed depends on software timing.

.. code-block:: python

   soft = machine.SoftI2C(scl=machine.Pin(44), sda=machine.Pin(45), freq=100000)
   third = SHT20(soft)
   print(third.temperature())

Resolve case labels separately from native GPIOs. On Ledong Max, ``P0`` maps to GPIO42. Use integer 42 directly for ``42``, ``IO42`` and ``GPIO42``. Bare 0 always means GPIO0. Check the map again when switching boards. Exclude unknown labels, reserved buttons and onboard buses.

Use ``machine.Pin``, ``machine.ADC`` and ``machine.PWM`` directly for basic IO. Verify polarity and initialize outputs inactive. Call ``deinit()`` when done with PWM. Use shared drivers for threshold detection, unit conversions and communication protocols. Water level and gas drivers use 0–4095 thresholds. Calibrate the trigger point in the actual environment.

This example reads a water level module connected to P0.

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

Camera, images and the LCD
--------------------------

``sensor`` captures frames. ``sensor.snapshot()`` returns an ``image.Image`` object, usually named ``img`` in examples. You can also create a blank image without a camera. Image processing and inference can run without an LCD.

.. list-table::
   :header-rows: 1
   :widths: 25 47 28

   * - Use case
     - Data flow
     - LCD owner
   * - Preview and detection boxes
     - ``sensor.snapshot()`` → draw on ``img`` → ``lcd.write(img)``
     - ``display.Display``
   * - Graphics, Chinese text and QR codes
     - Create an RGB565 image → use ``img.draw_string_utf8()`` or ``img.draw_qrcode()`` → ``lcd.write(img)``
     - ``display.Display``
   * - Players, touch buttons and menus
     - ``lvgl_port.init()`` → create labels and widgets → update their properties
     - LVGL
   * - Camera preview inside a UI
     - ``sensor.snapshot(pixels)`` → draw in the shared buffer → ``preview.invalidate()``
     - LVGL via ``lv.canvas``

**Direct display**. Create ``lcd = display.Display()``. ``lcd.write(img)`` fits the image to the screen by default. Use ``lcd.write(img, x=x, y=y, fit=False)`` to keep the original size. Drawing labels or boxes directly on a frame modifies its pixels. To keep results outside the preview, use LVGL labels or compose the image and text on a separate canvas. See ``example/06-Peripherals/01-Display/lcd_preview.py``.

**Images and touch input**. ``image.load()`` converts PNG or baseline JPEG data to an RGB565 image. For direct display, create ``tp = lcd_touch.Touch()``, poll ``tp.read()`` and release it with ``tp.deinit()``. Run ``example/06-Peripherals/03-Touch/touch_lcd.py`` to draw touch trails.

**Drawing on an image**. Use ``img.draw_qrcode(4, 36, text, scale=4)`` to draw a QR code, then ``lcd.write(img, fit=False)`` to show it at the original size. For a progress bar, draw the border and the filled area with two ``img.draw_rectangle()`` calls.

**Pixels and overlays**. Ledong Max firmware disables ``framebuf``. Draw with ``img.set_pixel()``, ``img.draw_line()``, ``img.draw_rectangle()`` and ``img.scroll()``. Overlay images with ``img.draw_image()``. Grayscale indices can select colors and opacity from 256-entry RGB565 and grayscale palettes. Binary images align rows to 32 bits. External display drivers that require a custom stride, a specific monochrome bit order or packed 2-bit or 4-bit grayscale need a layout conversion.

**LVGL display**. ``lvgl_port`` manages the panel and touch input. ``lvgl`` renders widgets. Direct display and LVGL cannot drive the same panel simultaneously. Release the current owner before switching. Call ``lcd.deinit()`` for direct display or ``lvgl_port.deinit()`` for LVGL.

**Buffer lifetime**. The default ``sensor.snapshot()`` reuses its capture buffer. Copy a frame or supply a separate writable buffer to keep its pixels. A 320 × 240 RGB565 preview takes 150 KiB and a 480 × 854 image takes 819840 bytes. ``example/06-Peripherals/05-LVGL/lvgl_camera.py`` allocates a single QVGA ``bytearray``, binds it with ``lv.canvas.set_buffer()`` and invalidates the canvas after capture. Keep the buffer alive until LVGL releases it. Check its size and row stride when changing resolution. Call ``sensor.shutdown()`` when capture ends.

**Shared GC0328 driver.** Set ``ESP_VISION_ENABLE_GC0328`` to ``ON`` in the target board's ``board.cmake`` to compile ``platform/sensors/gc0328/gc0328.c``. It registers a DVP detector with ``esp_cam_sensor`` at SCCB address ``0x21`` (PID ``0x9d``) and provides one 320 × 240 YUYV format. The board supplies DVP pins, SCCB bus, clock and reset wiring. Its capture backend must accept ``ESP_VISION_GC0328_PID`` and the dimensions in ``esp_vision_gc0328_format`` from ``sensors/gc0328/gc0328.h``. The Ledong Max board uses an external oscillator. Other boards must verify their timing before reusing the register table.

Display architecture and source files
-----------------------------------------

The board has one 480 × 854 ST7102 panel. Direct display submits images with ``display.Display.write()``. LVGL acquires the same panel through ``lvgl_port`` and redraws invalidated widgets. Both paths share the panel, backlight and ST7123 touch hardware. ``img.flush()`` sends a preview to the host without updating the onboard LCD.

For PNG and baseline JPEG loading, enable ``ESP_VISION_HAS_IMAGE_CODEC`` and freeze ``modules/_image_codec.py`` in the board manifest. The public entry point is ``image.load()``. The size check uses the target's ``ESP_VISION_LCD_WIDTH`` and ``ESP_VISION_LCD_HEIGHT`` to bound the longest edge and total pixel count in either orientation.

In this table, ``<board>`` stands for ``boards/LABPLUS_LEDONG_MAX_S31``.

.. list-table::
   :header-rows: 1
   :widths: 20 35 45

   * - Role
     - Interface or responsibility
     - Repository files
   * - Capture
     - ``sensor.snapshot()``
     - ``modules/py_sensor.c``, ``platform/camera_framebuffer.c``, ``platform/sensors/gc0328/``, ``<board>/camera.c``
   * - Files and buffers
     - ``image.load()`` returns an RGB565 image
     - ``modules/_image_codec.py``, ``modules/py_image.c``
   * - Image processing
     - ``image.Image``, drawing, Chinese text and QR codes
     - ``modules/py_image.c``, ``platform/esp_vision_shapes.c``, ``components/imlib/``
   * - Direct display
     - ``display.Display``, backlight and panel release
     - ``modules/py_display.c``, ``platform/display.c``
   * - Touch
     - ``lcd_touch.Touch`` or the LVGL input callback
     - ``modules/py_lcd_touch.c``, ``platform/lcd_touch.c``
   * - Widgets
     - ``lvgl`` widgets, ``lvgl_port`` setup and teardown
     - ``modules/py_lvgl_port.c``, ``cmake/lvgl_bindings.cmake``, ``lib/lv_binding_micropython/``
   * - Panel configuration
     - RGB timing, touch, backlight and panel commands
     - ``<board>/bmgr/board_devices.yaml``, ``<board>/bmgr/board_peripherals.yaml``, ``<board>/bmgr/st7102_init_cmds.h``
   * - Resources
     - Boot logo and shared Chinese font
     - ``assets/ledong_boot.jpg``, ``<board>/ledong_boot.S.in``, ``assets/heiti_22.c``, ``tools/prepare_heiti_font.py``
   * - Firmware options
     - Module switches, frozen modules and build integration
     - ``<board>/port/mpconfigboard.h``, ``<board>/port/mpconfigboard.cmake``, ``<board>/manifest.py``, ``micropython.cmake``
   * - Host preview
     - ``img.flush()``
     - ``modules/py_image.c``, ``platform/preview.c``

Pins and resources
------------------

Use ``educore`` only for courses or platforms that require EduCore. General examples use MicroPython and ``mpython``. In that teaching environment, ``educore.pin`` accepts GPIO42–47. GPIO61 is button A. GPIO24/25 are I²C0 SCL/SDA. Analog inputs use the board's calibrated 0–2 V range. Read onboard devices with ``button().status()``, ``accelerometer().X()`` (g) and ``compass().direction()`` from educore. External sound sensors and PWM speakers require a pin. Call ``deinit()`` on pins, servos and speakers when done.

Use ``display.Display()``, ``audio`` and ``mpython.rfid``. There are no ``button_b``, ``music``, ``lcd`` or ``rfid.rfid_522`` aliases. Callers own UART baud rate, timeout and cleanup. Validate external drivers with the actual module, power supply and firmware.

For an external MFRC522, use the hardware I²C1 configuration above with ``reader = rfid.Reader(bus1, address=0x2f)`` and call ``reader.uid()``. The onboard and external readers report their cards independently. Instances on the same hardware bus and address share one scanner. Call ``deinit()`` on each instance before reconfiguring the bus.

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
     - Call ``MDDRV8837(i2c).begin()`` before motor commands. ``IRReceiver(gpio).scan()`` polls standard NEC. ``Rfid().get_serial_num()`` uses the onboard reader. ``Rfid(bus).get_serial_num()`` uses an external reader. Either returns the UID as a little-endian decimal string or returns ``None``. Use native ``rfid`` for wallet operations.
   * - ``M/xgo``, ``M/helloFly``
     - ?
     - ``XGO(uart)`` reads battery and firmware only. ``helloFly.pyLink_pack`` and ``unpack`` handle PyLink frames only.
   * - ``M/font/``
     - ?
     - Use the shared Chinese font through ``img.draw_string_utf8()`` or LVGL. Legacy bitmap fonts are excluded.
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
     - Use the MicroPython BLE and ESP-NOW interfaces on enabled builds. The legacy wrappers are not bundled. Use the default ESP-NOW rate. ESP-IDF 6 configures rates per peer. This port does not support the global ``config(rate=...)`` setting.
   * - ``C/lib/k210_ai/``, ``C/lib/k230_ai/``, ``B/educore/k230_ai/``, ``C/smartcamera_new``, ``C/smartcamera_k230``, ``B/educore/_smartcamera``, ``B/educore/_camera1956``, ``V/``
     - ?
     - ``camera_uart.CameraUART(uart, model)`` supports K210, K230 and V831 fixed binary packets (type 1). ``send(cmd, subtype, data)`` takes up to eight bytes. ``receive()`` returns a tuple or ``None`` pending more input. Checksum errors raise ``ValueError``. No string protocol, model management or S31 inference.
   * - ``M/ai_cloud``, ``M/xunfei``, ``L/xunfei_llm_api``
     - ?
     - No bundled cloud clients. Baidu uses OAuth over HTTPS, Xunfei uses signed WSS and the LLM example targets test HTTPS services. Use a trusted relay with certificate verification, synchronized time and short-lived credentials. Obtain consent before uploading audio or images.

Networking and local rules
--------------------------

Use ``network.WLAN(network.STA_IF)`` for station mode. Start the connection with ``sta.connect(ssid, password)`` and wait for ``sta.isconnected()`` with a timeout. Use ``network.WLAN(network.AP_IF)`` for access point mode. If needed, call ``ntptime.settime()`` separately after connecting.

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

micro:bit / Z20 dual motor shield
---------------------------------

The Z20 firmware includes ``microbit_shield`` for the optional STM8S003 controller on shared I²C0. Edge contacts P19 (SCL, GPIO43) and P20 (SDA, GPIO44) carry the bus. Reserve 7-bit address ``0x11`` for the shield. It provides M1 and M2 only, with no battery, power-off or speed feedback commands.

After ``from microbit_shield import M1, M2, motor``, use ``motor.set_speed(M1, 40)`` for M1. Integer speeds range from -100 to 100. Negative values reverse direction and zero stops the motor. Call ``motor.stop(M1)`` and wait for the shaft to stop before reversing. Use ``motor.stop()`` in ``finally`` for both channels. ``microbit_shield.deinit()`` stops active channels and leaves the bus available. Z20 soft reset attempts to stop active motors. Power loss and bus faults can prevent delivery. Raise the wheels before running ``example/labplus/robot/microbit_shield_motors.py``.

The HY2.0 four-pin sockets and three-pin servo headers pass through edge signals. On Z20 translate labels once with ``mpython.PIN_MAP`` and use ``machine.Pin``, ``machine.ADC``, ``machine.PWM`` or the servo driver. On micro:bit use native pin objects and the standalone driver with ``microbit.i2c.write``.

Z20 servo and buzzer
--------------------

Prefer ``servo.Servo`` for servo control. Stop any active buzzer PWM first. Before creating servo PWM, Z20 drives ``mpython.BUZZER_PIN`` (GPIO21) low to reduce speaker noise. Keep the buzzer off while servos are active. For earlier firmware, ``example/labplus/z20/servo_center.py`` explicitly drives GPIO21 low. The example uses P0 (GPIO1). Check the servo supply and pulse range, then release PWM with ``deinit()`` in ``finally``.

LabPlus R1 robot car
--------------------

Z20 freezes the case-sensitive ``labplus_R1`` module. For micro:bit MicroPython, copy ``modules/labplus/labplus_R1.py`` and, as needed, ``hcsr04.py`` and ``ir_remote.py``. Check available memory, microsecond timing and ``machine.time_pulse_us`` support for sonar and infrared. Disconnect power before inserting the controller. Check the `R1 wiring guide <https://wiki.labplus.cn/src/products/labplus-r1/resources.html>`_ for power and switches.

``Robot()`` checks the CH582M on shared P19/P20 I²C at 7-bit address ``0x12`` for ID ``0x5A`` and protocol ``0x14``. Start with the read-only ``example/labplus/robot/labplus_r1_sensors.py``. The five line readings run left to right with the leftmost sensor in bit 0. If illumination is needed, allow at least one 10 ms sample after ``line_led(True)``.

Raise both wheels before testing. For single-wheel control, ``motor(0, speed)`` selects the left wheel and 1 selects the right. Speed ranges from −100 to 100. Stopping exits PID. Z20 attempts to stop motion initiated by this driver at soft reset. Loss of host power or bus communication can prevent stopping.

.. code-block:: python

    from labplus_R1 import Robot
    from time import sleep

    car = Robot()
    try:
        car.drive(25, 25)
        sleep(1)
    finally:
        car.stop()

* CH582M controls ``servo(0, 90)`` (channels 0/1, None disables output), ``rgb(1, 4)`` (red and blue headlights), ``light()``, ``line()``, ``line_dig()`` and ``pid_start()``. PID drives the wheels. Button calibration spins the chassis and ``factory_reset()`` erases line calibration.
* On the host, ``bottom(None, 8, 0, 0)`` sets all four P15 LEDs to dim red, with individual indices 0 through 3. Enable the P0 buzzer switch for ``beep()``. Poll P16 with ``ir_button()`` for a NEC command or None. Optional sonar uses ``distance_cm()`` with P14 trigger and P13 echo, raising OSError on timeout. Level shift 5 V echo signals to 3.3 V.

R1 supports extended NEC addresses. The dashboard uses ``IRReceiver(PIN_MAP["P16"], extended=True)`` with ``start_capture()`` to buffer falling edges, polls ``scan()`` and calls ``deinit()`` on exit. Command complements are still validated. Use one receiver at a time on P16.

For the 17-key R1 remote at ``0xBF00``, use ``r1_remote.Remote`` on Z20. Digits, star and hash are strings. The direction pad returns ``UP``, ``LEFT``, ``OK``, ``RIGHT`` or ``DOWN``. No key returns None. Use ``read(True)`` for held-key repeats. Key 1 has code zero. Standalone installations need updated ``ir_remote.py`` and ``r1_remote.py``.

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

Updated Z20 firmware timestamps up to 256 falling edges in the P16 GPIO interrupt. Poll before each display or sensor task and avoid long sleeps. Overflow discards the oldest edges and the decoder waits for the next leader. Show the last key and a press counter for consecutive identical commands. Ignore repeats for toggles. For sustained motion, use ``read(True)`` and stop when valid frames time out.
