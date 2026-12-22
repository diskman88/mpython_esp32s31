# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Ledong Max classroom APIs, with no live network, GPIO or storage writes."""
import importlib
import json
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import Mock, call, patch


ROOT = Path(__file__).resolve().parents[2]
EXT = ROOT / "modules/labplus"
MQTT = ROOT / "lib/micropython/lib/micropython-lib/micropython/umqtt.simple"


class TestExtensions(unittest.TestCase):
    def setUp(self):
        from tools.tests.test_ledong_mpython import load_facade
        self.board = Mock()
        facade = load_facade()
        self.board._gpio = facade._gpio
        self.board.i2c.sda = facade.i2c.sda
        self.board.i2c.scl = facade.i2c.scl
        for context in (
            patch.dict(sys.modules, mpython=self.board, machine=Mock()),
            patch.object(sys, "path", [str(EXT), str(MQTT)] + sys.path),
            patch.object(time, "ticks_diff", lambda a, b: a - b, create=True),
            patch.object(time, "sleep_ms", lambda ms: None, create=True),
        ):
            context.start()
            self.addCleanup(context.stop)
        for path in EXT.glob("*.py"):
            sys.modules.pop(path.stem, None)

    def test_imports_are_passive(self):
        for path in EXT.glob("*.py"):
            importlib.import_module(path.stem)
        self.assertFalse(self.board.mock_calls)

    def test_pin_and_sensor_units(self):
        import educore
        with self.assertRaises(ValueError):
            educore.pin(5)
        with self.assertRaises(ValueError):
            educore.button("b")
        self.board.barometer.read.return_value = (21, 101325)
        self.assertEqual(educore.pressure().read(), 1013.25)
        self.board.light.read.return_value = 42
        self.assertEqual(educore.light().read(), 42)
        self.assertTrue(educore._shared_i2c(25, 24))
        self.assertFalse(educore._shared_i2c(20, 19))
        self.board.i2c.sda, self.board.i2c.scl = 20, 19
        self.assertTrue(educore._shared_i2c(20, 19))
        self.assertFalse(educore._shared_i2c(25, 24))
        self.assertTrue(educore._shared_i2c(None, None))
        with self.assertRaises(ValueError):
            educore.pin(0)
        p = educore.pin(47)
        p.write_analog(512)
        p.deinit()
        sys.modules["machine"].PWM.return_value.deinit.assert_called_once()

    def test_bluebit_exports_and_injected_inputs(self):
        import bluebit
        from sht20 import SHT20
        from ultrasonic import Ultrasonic
        from mfrc import Scan_Rfid
        from gas import GasSensor
        self.assertIs(bluebit.SHT20, SHT20)
        self.assertIs(bluebit.Ultrasonic, Ultrasonic)
        self.assertIs(bluebit.Scan_Rfid_Edu, Scan_Rfid)
        bus = self.board.i2c()
        self.assertIs(SHT20(bus).i2c, bus)
        self.assertIs(bluebit.GasSensor, GasSensor)
        machine = sys.modules["machine"]
        adc = machine.ADC.return_value
        for cls, threshold, high in [(GasSensor, 2000, True), (bluebit.IRObstacle, 1500, False),
                                     (bluebit.WaterLevelSensor, 1500, True),
                                     (bluebit.SoilHumiditySensor, 2500, False)]:
            for pin in ("P0", 0, 24, 25, 61):
                with self.assertRaises(ValueError):
                    cls(pin)
            sensor = cls(42)
            machine.Pin.assert_called_with(42)
            for value in (0, threshold - 1, threshold, threshold + 1, 4095):
                adc.read_u16.return_value = round(value * 65535 / 4095)
                self.assertEqual(sensor.get_raw_val(), value)
                self.assertEqual(sensor.detect(), value >= threshold if high else value <= threshold)
            sensor.deinit()
        self.assertEqual(adc.deinit.call_count, 4)

    def test_shared_i2c_drivers_use_only_the_supplied_bus(self):
        from sht20 import SHT20
        from ultrasonic import Ultrasonic
        bus = Mock()
        bus.readfrom.side_effect = [b"\x80\x03", b"\x40\x03", b"\x78\x00"]
        climate = SHT20(bus)
        distance = Ultrasonic(bus)
        self.assertAlmostEqual(climate.temperature(), 41.01)
        self.assertAlmostEqual(climate.humidity(), 25.25)
        self.assertEqual(distance.distance(), 12)
        self.assertEqual(bus.mock_calls, [
            call.writeto(0x40, b"\xf3"), call.readfrom(0x40, 2),
            call.writeto(0x40, b"\xf5"), call.readfrom(0x40, 2),
            call.writeto(0x0b, b"\x01"), call.readfrom(0x0b, 2),
        ])
        self.board.i2c.assert_not_called()
        with self.assertRaises(TypeError):
            SHT20()

    def test_classroom_i2c_uses_board_instance(self):
        import educore
        bus = self.board.i2c.return_value
        bus.readfrom.side_effect = [b"\x64\x00", b"\x00\x64"]
        self.assertEqual(educore.ultrasonic().distance(), 10)
        self.assertEqual(educore.force().dev.common_measure(), 1)
        self.assertEqual(bus.readfrom.call_args_list, [call(0x0b, 2), call(0x6f, 2)])

    def test_portable_protocols_do_not_import_board_drivers(self):
        import ast
        for path in (ROOT / "modules/labplus").glob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf8"))
            names = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
            names.update(a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names)
            self.assertFalse(names & {"_ledong_adc", "bluebit"}, path.name)
            if path.stem == "educore":
                continue  # This adapter consumes the selected board's public peripherals.
            if path.stem == "r1_remote":
                self.assertNotIn("machine", names)
                imports = [a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)
                           and n.module == "mpython" for a in n.names]
                self.assertEqual(imports, ["PIN_MAP"])
                continue
            if path.stem == "labplus_R1":
                imports = {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)
                           and n.module == "mpython" for a in n.names}
                self.assertEqual(imports, {"i2c", "PIN_MAP"})
                continue
            if path.stem == "microbit_shield":
                # This edge connector is wired to the host's default bus.
                self.assertNotIn("machine", names)
                imports = [n for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module == "mpython"]
                self.assertEqual([[a.name for a in n.names] for n in imports], [["i2c"]])
                continue
            if path.stem == "siot":
                self.assertNotIn("mpython", names)
                continue
            if path.stem not in ("_lp_analog", "hcsr04", "servo", "pm25", "ir_remote"):
                self.assertFalse(names & {"machine", "mpython"}, path.name)
            else:
                for node in ast.walk(tree):
                    if isinstance(node, ast.ImportFrom) and node.module == "mpython":
                        self.assertEqual([n.name for n in node.names], ["_gpio"])

    def test_uid(self):
        from mfrc import Rfid
        driver = Mock()
        native = driver.Reader.return_value
        native.uid.side_effect = [None, b"\x01\x02\x03\x04", OSError("FIFO self-test")]
        with patch.dict(sys.modules, rfid=driver):
            reader = Rfid()
            driver.Reader.assert_not_called()
            self.assertIsNone(reader.get_serial_num())
            self.assertEqual(reader.serial_number(), "67305985")
            with self.assertRaises(OSError):
                reader.get_serial_num()
            driver.Reader.assert_called_once_with(None, address=None)
            reader.deinit()
            reader.deinit()
            native.deinit.assert_called_once()

    def test_rfid_accepts_legacy_bus_provider(self):
        from mfrc import Rfid
        driver = Mock()
        driver.Reader.return_value.uid.return_value = None
        with patch.dict(sys.modules, rfid=driver):
            reader = Rfid(self.board.i2c)
            self.board.i2c.assert_not_called()
            self.assertIsNone(reader.get_serial_num())
            driver.Reader.assert_called_once_with(self.board.i2c.return_value, address=None)
            reader.deinit()

    def test_external_rfid_needs_no_board_module(self):
        from mfrc import Scan_Rfid
        driver = Mock()
        bus = object()
        driver.Reader.return_value.uid.return_value = b"1234"
        with patch.dict(sys.modules, rfid=driver, mpython=None):
            scanner = Scan_Rfid(bus, 0x28)
            self.assertEqual(scanner.scanning().uid, b"1234")
            driver.Reader.assert_called_once_with(bus, address=0x28)
            scanner.deinit()
            driver.Reader.return_value.deinit.assert_called_once()

    def test_i2c(self):
        import bluebit
        bus = Mock()
        bus.readfrom.side_effect = [b"\x78\x00", b"\xff\x9c", b"\x01\xe0"]
        self.assertEqual(bluebit.Ultrasonic(bus).distance(), 12)
        bus.writeto.assert_called_once_with(11, b"\x01")
        self.assertEqual(bluebit.DelveBit(111, bus).common_measure(), -1)
        self.assertEqual(bluebit.AmbientLight(bus).getLight(), 400)
        bus.readfrom_mem.side_effect = [b"\x15", b"\xff\xff\xff\x00\x00\x01", b""]
        optical = bluebit.MAX30102(bus)
        self.assertEqual(optical.read_fifo(), (262143, 1))
        with self.assertRaises(OSError):
            optical.read_fifo()
        import hrcalc
        self.assertEqual(hrcalc.calc_hr_and_spo2([1]*100, [1]*100), (-999, False, -999, False))

    def test_nmea(self):
        from ATGM336H_5N import GPS
        uart = Mock()
        uart.readline.return_value = b"$GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W*6A\r\n"
        gps = GPS(uart)
        gps.GNSS_Read()
        self.assertTrue(gps.GNSS_Parese())
        self.assertAlmostEqual(gps.latitude, 48.1173)
        gps.GNSS_Buffer = gps.GNSS_Buffer[:-2] + "00"
        with self.assertRaises(ValueError):
            gps.GNSS_Parese()
        self.assertFalse(gps.DataIsUseful)

    def test_serial_integrity(self):
        import weather
        import helloFly
        msg = helloFly.pyLink_pack(2, b"\x08")
        self.assertEqual(msg, b"\xbb\x02\x02\x08\xc7")
        self.assertEqual(helloFly.unpack(msg), (2, b"\x08"))
        with self.assertRaises(ValueError):
            helloFly.unpack(msg[:-1] + b"\x00")
        self.assertEqual(weather._crc(b"123456789"), b"\x37\x4b")
        uart = Mock()
        uart.write.return_value = 8
        packet = b"\x0a\x03\x02\x00\x17"
        uart.read.side_effect = [packet + weather._crc(packet), packet + b"\x00\x00", None]
        station = weather.WEATHER(uart)
        self.assertEqual(station.read_rainfall(), 2.3)
        with self.assertRaises(ValueError):
            station.read_rainfall()
        with self.assertRaises(OSError):
            station.read_rainfall()

    def test_camera_fragments(self):
        from camera_uart import CameraUART
        for model in ("K210", "K230", "V831"):
            uart = Mock()
            uart.write.side_effect = len
            camera = CameraUART(uart, model)
            camera.send(2, 3)
            tx = uart.write.call_args[0][0]
            self.assertEqual(tx[-1], sum(tx[:-1]) & 255)
            data = bytes(4 if model == "V831" else 6)
            frame = (b"\xbb" if model == "V831" else b"\xbb\xaa") + b"\x01\x02\x03" + data
            uart.any.return_value = 32
            uart.read.side_effect = [b"!" + frame[:4], frame[4:] + bytes([sum(frame) & 255]), frame + b"\0"]
            self.assertIsNone(camera.receive())
            self.assertEqual(camera.receive(), (2, 3, data))
            with self.assertRaises(ValueError):
                camera.receive()

    def test_camera_resync_after_bad_packet(self):
        from camera_uart import CameraUART
        uart = Mock()
        uart.any.return_value = 36
        frame = bytes([187, 170, 1, 4, 5]) + bytes(6)
        good = frame + bytes([sum(frame) & 255])
        uart.read.return_value = frame + bytes(1) + good + good
        camera = CameraUART(uart, "K230")
        with self.assertRaises(ValueError):
            camera.receive()
        for _ in range(2):
            self.assertEqual(camera.receive(), (4, 5, bytes(6)))
        uart.read.assert_called_once()

    def test_classroom_oled_uses_one_native_image(self):
        import educore
        display, image = Mock(), Mock()
        lcd, img = display.Display.return_value, image.Image.return_value
        with patch.dict(sys.modules, display=display, image=image):
            educore.oled.print('one\ntwo')
            img.draw_string_utf8.assert_any_call(0, 24, 'two', color=65535, auto_wrap=True)
            lcd.write.assert_called_once_with(img, fit=False)
            educore.oled.clear()
            display.Display.assert_called_once()
            image.Image.assert_called_once()
            self.assertEqual(img.clear.call_count, 2)
            educore.oled.deinit()
            educore.oled.deinit()
            lcd.deinit.assert_called_once()
            image.Image.side_effect = MemoryError
            with self.assertRaises(MemoryError):
                educore.oled.print('test')
            self.assertEqual(lcd.deinit.call_count, 2)

    def test_educore_wifi_uses_station_without_ntp(self):
        import educore
        network = Mock()
        sta = network.WLAN.return_value
        sta.isconnected.side_effect = [False, True, True]
        sta.ifconfig.return_value = ('192.0.2.1',)
        with patch.dict(sys.modules, network=network, ntptime=None), \
                patch.object(time, 'ticks_ms', return_value=0, create=True):
            educore.wifi.connect('test', 'password')
            sta.connect.assert_called_once_with('test', 'password')
            self.assertTrue(educore.wifi.status())
            self.assertIn('192.0.2.1', educore.wifi.info())
            sta.isconnected.side_effect = None
            sta.isconnected.return_value = True
            sta.config.return_value = 'test'
            educore.wifi.connect('test', 'password')
            sta.disconnect.assert_not_called()
            sta.isconnected.return_value = False
            with self.assertRaises(OSError):
                educore.wifi.connect('test', 'password', timeout=0)
            sta.disconnect.assert_called_once()
            with self.assertRaises(ValueError):
                educore.wifi.connect('test', 'password', timeout=-1)

    def test_rules(self):
        from smart_home_rules import SmartHomeRules
        calls = []
        rules = SmartHomeRules(now_ms=lambda: now)
        rules.add_event("hot", lambda: value, ">", 30, lambda: calls.append(now), 10, 100)
        for now, value in [(0, 31), (5, 30), (10, 31), (20, 32), (30, 32),
                           (40, 20), (50, 40), (60, 40), (120, 41), (140, 40)]:
            rules.tick()
        self.assertEqual(calls, [20, 120])

    def test_mqtt(self):
        import siot
        with self.assertRaises(ValueError):
            siot.iot("s31", "localhost", password="unused")
        client = siot.iot("s31", "localhost")
        callback = Mock()
        with patch.object(siot.MQTTClient, "subscribe") as subscribe:
            client.subscribe("room", callback)
            subscribe.side_effect = OSError()
            with self.assertRaises(OSError):
                client.subscribe("room", Mock())
        client.cb(b"room", b"on")
        callback.assert_called_once_with(b"room", b"on")
        with self.assertRaises(ValueError):
            client.subscribe("#", callback)

    def test_endpoints(self):
        from smart_home_mqtt import SmartHomeMQTT
        home = SmartHomeMQTT("localhost", "test", None, None, "room", now_ms=lambda: 0)
        home.client = Mock()
        actions = []
        home.register_endpoint("light", "lamp", lambda: actions[-1], {"set": actions.append})
        home.execute_action("light", "set", {"on": True})
        topic, msg = home.client.publish.call_args[0]
        self.assertEqual(topic, "sh/v1/room")
        self.assertEqual(json.loads(msg)["data"], {"on": True})
        with self.assertRaises(KeyError):
            home.execute_action("light", "unknown", {})

    def test_http(self):
        from tinywebio import Server
        server = Server()

        @server.route("/status")
        def status(request, response, board):
            response.make({"path": request.path})

        with patch("tinywebio.socket.socket"):
            server.start()
        for query, code in [(b"GET /status", b"200"), (b"GET /", b"404"),
                            (b"POST /status", b"400"), (b"GET /" + b"a"*2048, b"400")]:
            client = Mock()
            server._listener.accept.return_value = client, None
            client.recv.side_effect = [query, b" HTTP/1.0\r\n\r\n"]
            server.poll()
            reply = client.sendall.call_args[0][0]
            self.assertTrue(reply.startswith(b"HTTP/1.0 " + code))
            client.close.assert_called_once()
        server.stop()

    def test_force_cleanup_on_timeout(self):
        from forece import Forece
        bus = Mock()
        bus.readfrom_mem.return_value = b"\x00"
        with patch.object(time, "ticks_ms", side_effect=[1, 103], create=True):
            with self.assertRaises(OSError):
                Forece(bus).read()
        bus.writeto_mem.assert_called_with(0x50, 0xf6, b"\x00")

    def test_sensor_id_and_bank_restore(self):
        from apds9960 import Gesture
        from paj7620 import PAJ7620
        bus = Mock()
        bus.readfrom_mem.return_value = b"\x00"
        with self.assertRaises(OSError):
            Gesture(bus)
        bus.readfrom_mem.side_effect = [b"\xab", b"\x34\x12", b"\x20"]
        self.assertEqual(Gesture(bus).readAmbientLight(), 0x1234)
        with self.assertRaises(ValueError):
            PAJ7620(bus, profile=[(0xef, 1), (1, 256)])
        bus.writeto_mem.assert_called_with(0x73, 0xef, b"\x00")

    def test_motor_init_required(self):
        from mddrv8837 import MDDRV8837
        bus = Mock()
        drv = MDDRV8837(bus)
        with self.assertRaises(OSError):
            drv.set_motor(1, 100)
        self.assertFalse(bus.mock_calls)
        bus.readfrom_mem.return_value = b"\xff"
        drv.begin()
        drv.set_motor(1, -300)
        bus.writeto_mem.assert_called_with(0x20, 0x17, b"\xff")
        with self.assertRaises(ValueError):
            drv.set_motor(5, 0)

    def test_standard_nec(self):
        from ir_remote import IRReceiver
        ir = IRReceiver(42)
        with patch.object(time, "ticks_ms", return_value=300, create=True):
            for data in (0xda25ff00, 0xdb25ff00):
                pulses = [9000, 4500]
                for i in range(32):
                    pulses.extend([560, 1690 if data & (1 << i) else 560])
                ir._pulse = Mock(side_effect=pulses)
                if data == 0xda25ff00:
                    self.assertEqual(ir.scan()[-1], 0x25)
                else:
                    with self.assertRaises(ValueError):
                        ir.scan()

    def test_dust_led_off_on_failure(self):
        import pm25
        adc = sys.modules["machine"].ADC.return_value
        led = sys.modules["machine"].Pin.return_value
        dust = pm25.PM25(42, 43)
        adc.read_uv.side_effect = OSError()
        with patch.object(time, "sleep_us", create=True):
            with self.assertRaises(OSError):
                dust.read()
        led.value.assert_called_with(0)
