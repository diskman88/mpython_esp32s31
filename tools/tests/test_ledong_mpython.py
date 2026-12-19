# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Exercise the board facade with instrumented peripheral drivers."""
import importlib.util
import io
from pathlib import Path
import sys
import time
import types
import unittest
import zlib
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]


class FakePin:
    IN = 0
    OUT = 5
    OPEN_DRAIN = 6
    PULL_UP = 1
    IRQ_FALLING = 2
    IRQ_RISING = 4

    def __init__(self, *args):
        self.args = args
        self.level = 1
        self.handler = None

    def value(self, *args):
        if args:
            self.level = args[0]
        return self.level

    def irq(self, *args, **kwargs):
        self.handler = kwargs.get('handler')
        return ('irq', args, kwargs)


def load_facade():
    spec = importlib.util.spec_from_file_location('ledong_mpython_test', ROOT / 'boards/LABPLUS_LEDONG_MAX_S31/mpython.py')
    module = importlib.util.module_from_spec(spec)
    sensor_spec = importlib.util.spec_from_file_location('ledong_sensors', ROOT / 'boards/LABPLUS_LEDONG_MAX_S31/ledong_sensors.py')
    sensor_module = importlib.util.module_from_spec(sensor_spec)
    sensor_spec.loader.exec_module(sensor_module)
    modules = {'machine': sys.modules.get('machine', types.SimpleNamespace(Pin=FakePin)),
               'ledong_sensors': sensor_module,
               'mpython_tft': types.SimpleNamespace(TFT_displayer=object)}
    with patch.dict(sys.modules, modules):
        spec.loader.exec_module(module)
    return module


class BoardFacadeTests(unittest.TestCase):
    def setUp(self):
        ctx = patch.object(sys, "path", [str(ROOT / "drivers/labplus")] + sys.path)
        ctx.start()
        self.addCleanup(ctx.stop)

    def test_native_gpio_only(self):
        class Pin(FakePin):
            objects = {}

            def __new__(cls, number, *args):
                return cls.objects.setdefault(number, object.__new__(cls))

        with patch.dict(sys.modules, machine=types.SimpleNamespace(Pin=Pin)):
            board = load_facade()
            self.assertEqual(board.MPythonPin(Pin(42)).id, 42)
            for invalid in (0, True, 61, 24, 25, "P0", "PORT2", "GPIO42"):
                with self.assertRaises(ValueError):
                    board.MPythonPin(invalid)

    def test_io_modes_and_cleanup(self):
        class Pin(FakePin):
            def __init__(self, *args, value=None):
                super().__init__(*args)
                self.level = value
        from unittest.mock import Mock
        pwm = Mock()
        machine = types.SimpleNamespace(Pin=Pin, PWM=lambda *a, **kw: pwm)
        adc = types.SimpleNamespace(read_mv=lambda gpio: {42: 0, 43: 2000}[gpio])
        with patch.dict(sys.modules, machine=machine, _ledong_adc=adc, mpython=load_facade()):
            from labplus_io import AnalogInput, DualAnalogInput, DigitalOutput, DigitalInput, PWMOutput
            with DualAnalogInput(42, 43) as stick:
                self.assertEqual(stick.read(), (0, 4095))
            with self.assertRaises(ValueError):
                DualAnalogInput(42, 42)
            with self.assertRaises(ValueError):
                DualAnalogInput(24, 25)
            with AnalogInput(43) as knob:
                self.assertEqual(knob.percent(), 100)
                self.assertTrue(knob.detect(4095))
            with DigitalOutput(42, active_level=0) as out:
                self.assertEqual(out._pin.Pin.level, 1)
                out.on()
                self.assertEqual(out._pin.Pin.level, 0)
            self.assertEqual(out._pin.Pin.level, 1)
            with DigitalInput(42) as button:
                button._pin.Pin.level = 0
                self.assertTrue(button.active(0))
            with PWMOutput(43, freq=500) as led:
                led.write(512)
                with self.assertRaises(ValueError):
                    led.write(1024)
            pwm.duty.assert_called_with(0)
            pwm.deinit.assert_called_once()

    def test_uuid_uses_factory_id_and_propagates_errors(self):
        board = load_facade()
        machine = types.SimpleNamespace(unique_id=lambda: b'\x00\x1a\x2b\x3c\x4d\xfe')
        with patch.dict(sys.modules, {'machine': machine}):
            self.assertEqual(board.uuid(), '001A2B3C4DFE')
            def fail():
                raise OSError('factory ID unavailable')
            machine.unique_id = fail
            with self.assertRaisesRegex(OSError, 'factory ID unavailable'):
                board.uuid()

    def test_battery_motor_and_power_share_controller(self):
        calls = []
        fail_close = [True]
        def close():
            calls.append(('deinit',))
            if fail_close[0]:
                raise OSError('stop failed')
        def set_motor(number, speed):
            calls.append(('motor', number, speed))
            if number not in (1, 2) or not -100 <= speed <= 100:
                raise ValueError('invalid motor')
        driver = types.SimpleNamespace(init=lambda: calls.append(('init',)),
                                       battery_mv=lambda: 3921, set_motor=set_motor,
                                       power_off=lambda: calls.append(('power_off',)), deinit=close)
        with patch.dict(sys.modules, {'shield': driver}):
            board = load_facade()
            self.assertEqual(calls, [])
            self.assertEqual(board.battery.voltage(), 3921)
            board.motor.set_speed(1, -50)
            with self.assertRaises(ValueError):
                board.motor.set_speed(3, 0)
            board.power_off()
            self.assertEqual(calls.count(('init',)), 1)
            self.assertIn(('motor', 1, -50), calls)
            self.assertIn(('power_off',), calls)
            with self.assertRaisesRegex(OSError, 'stop failed'):
                board.deinit()
            fail_close[0] = False
            board.deinit()
            self.assertEqual(calls.count(('deinit',)), 2)
            self.assertEqual(board.battery.voltage(), 3921)
            self.assertEqual(calls.count(('init',)), 2)

    def test_sensor_startup_waits_once_per_open(self):
        board = load_facade()
        calls = []
        def driver(name):
            return types.SimpleNamespace(init=lambda: calls.append((name, 'init')),
                                         read=lambda: calls.append((name, 'read')),
                                         deinit=lambda: calls.append((name, 'deinit')))
        with patch.dict(sys.modules, imu=driver('imu'), barometer=driver('pressure')), \
                patch.object(time, 'sleep', lambda seconds: calls.append(('wait', seconds))):
            for sensor, name, delay in [(board.imu, 'imu', 0.05), (board.barometer, 'pressure', 0.26)]:
                calls.clear()
                for _ in range(2):
                    sensor.read()
                    sensor.read()
                    sensor.deinit()
                self.assertEqual(calls, [(name, 'init'), ('wait', delay), (name, 'read'),
                                         (name, 'read'), (name, 'deinit')] * 2)

    def test_reference_sensors_share_managed_i2c_and_drivers(self):
        calls = []
        bus = object()
        offsets = {}
        class NVS:
            def __init__(self, namespace): self.namespace = namespace
            def get_i32(self, key):
                if (self.namespace, key) not in offsets: raise OSError('missing')
                return offsets[(self.namespace, key)]
            def set_i32(self, key, value): offsets[(self.namespace, key)] = value
            def commit(self): pass
        def fake_driver(name, result):
            return types.SimpleNamespace(init=lambda *a: calls.append((name, 'init', a)),
                                         read=lambda: result,
                                         configure=lambda *a: calls.append((name, 'configure', a)),
                                         deinit=lambda: calls.append((name, 'deinit')))
        imu = fake_driver('imu', (9.807, 0.0, -9.807, 10.0, 20.0, 30.0, 24.0))
        magnetic = fake_driver('magnetometer', (1.0, -2.0, 3.0))
        light = fake_driver('light', (42.56, 212))
        machine = types.SimpleNamespace(Pin=FakePin, I2C=lambda *a: calls.append(('i2c', a)) or bus)
        modules = {'machine': machine, 'esp32': types.SimpleNamespace(NVS=NVS),
                   'imu': imu, 'magnetometer': magnetic, 'light': light}
        with patch.dict(sys.modules, modules):
            board = load_facade()
            with patch.dict(sys.modules, {'mpython': board}):
                self.assertEqual(calls, [])
                self.assertAlmostEqual(board.accelerometer.get_x(), 1.0)
                self.assertEqual(board.gyroscope.get_z(), 30.0)
                board.accelerometer.set_range(board.MOTION.Accelerometer.RANGE_16G)
                self.assertIn(('imu', 'configure', (False, True, 3)), calls)
                direct_accel = board.MOTION.Accelerometer()
                direct_accel.set_range(board.MOTION.Accelerometer.RANGE_4G)
                direct_accel.set_resolution(6)
                board.imu.deinit()
                calls.clear()
                self.assertAlmostEqual(direct_accel.get_x(), 1.0)
                self.assertEqual(calls[:3], [('imu', 'init', ()),
                                             ('imu', 'configure', (False, True, 1)),
                                             ('imu', 'configure', (False, False, 6))])
                board.gyroscope.set_ODR(4)
                self.assertIn(('imu', 'configure', (True, False, 4)), calls)
                board.accelerometer.set_offset(x=0.25)
                self.assertAlmostEqual(board.accelerometer.get_x(), 1.25)
                self.assertEqual(offsets[('offset_a', 'x')], 25000)
                with self.assertRaises(NotImplementedError):
                    board.accelerometer.wom_config()
                sensor = board.Magnetic()
                self.assertIs(sensor.i2c, bus)
                self.assertAlmostEqual(sensor.get_x(), -10.0)
                self.assertAlmostEqual(sensor.get_y(), 20.0)
                self.assertAlmostEqual(sensor.get_z(), 30.0)
                sensor.peeling()
                self.assertAlmostEqual(sensor.get_field_strength(), 0)
                sensor.clear_peeling()
                self.assertAlmostEqual(sensor.get_field_strength(), 1400 ** 0.5)
                self.assertEqual(board.light.read(), 42.56)
                self.assertEqual(board.light.read_raw(), 212)
                self.assertIn(('light', 'init', (1,)), calls)
                with self.assertRaises(OSError):
                    board.LTR_308ALS(bus, gain=0).read()
                with self.assertRaises(ValueError):
                    board.LTR_308ALS(object())
                board.deinit()
                self.assertIn(('light', 'deinit'), calls)
                self.assertIn(('imu', 'deinit'), calls)
                self.assertIn(('magnetometer', 'deinit'), calls)
                board.LTR_308ALS(bus, gain=0).read()
                self.assertIn(('light', 'init', (0,)), calls)
                self.assertTrue(all(entry[1] == (0,) for entry in calls if entry[0] == 'i2c'))

    def test_wifi_station_timeout_retry_and_access_point(self):
        calls = []
        ticks = [0]
        class WLAN:
            SEC_OPEN, SEC_WPA_WPA2 = 0, 4
            def __init__(self):
                self.enabled = False
                self.connected = False
                self.fail_config = False
            def isconnected(self): return self.connected
            def active(self, *args):
                if args:
                    self.enabled = args[0]
                    calls.append(('active', args[0]))
                return self.enabled
            def connect(self, ssid, password):
                calls.append(('connect', ssid, password))
            def disconnect(self):
                self.connected = False
                calls.append(('disconnect',))
            def config(self, **kwargs):
                calls.append(('config', kwargs))
                if self.fail_config:
                    raise OSError('config failed')
        sta, ap = WLAN(), WLAN()
        network = types.SimpleNamespace(STA_IF=0, AP_IF=1, WLAN=lambda mode: (sta, ap)[mode])
        with patch.dict(sys.modules, {'network': network}), \
                patch.object(time, 'ticks_ms', lambda: ticks[0], create=True), \
                patch.object(time, 'ticks_diff', lambda a, b: a - b, create=True), \
                patch.object(time, 'sleep_ms', lambda ms: ticks.__setitem__(0, ticks[0] + ms), create=True):
            board = load_facade()
            manager = board.wifi()
            self.assertEqual(manager.connectWiFi.__defaults__, (10000,))
            self.assertIs(manager.sta, sta)
            self.assertIs(manager.ap, ap)
            self.assertFalse(manager.isconnected())
            with self.assertRaisesRegex(ValueError, 'length'):
                manager.connectWiFi('x' * 33, 'secret')
            self.assertEqual(calls, [])
            with self.assertRaisesRegex(OSError, 'timed out'):
                manager.connectWiFi('hidden', 'password', timeout=250)
            self.assertEqual(ticks[0], 300)
            sta.connected = True
            with patch.object(board, 'sync_ntp', lambda **kw: calls.append(('ntp', kw)) or False), \
                    patch.object(time, 'sleep_ms', lambda ms: setattr(sta, 'connected', True), create=True):
                manager.connectWiFi('network', 'password')
            self.assertIn(('disconnect',), calls)
            self.assertIn(('ntp', {'utc': 0, 'host': 'time.windows.com'}), calls)
            manager.disconnectWiFi()
            self.assertFalse(sta.enabled)
            self.assertFalse(sta.connected)
            manager.enable_APWiFi('open')
            self.assertIn(('config', {'essid': 'open', 'password': b'', 'authmode': 0, 'channel': 10}), calls)
            manager.disable_APWiFi()
            with self.assertRaises(ValueError):
                manager.enable_APWiFi('ap', 'short')
            ap.fail_config = True
            with self.assertRaisesRegex(OSError, 'config failed'):
                manager.enable_APWiFi('ap', 'password')
            self.assertFalse(ap.enabled)
            attempts = []
            def connect(*args):
                attempts.append(args)
                if len(attempts) == 1:
                    raise OSError('temporary')
                sta.connected = True
            manager.connectWiFi = connect
            with patch.object(time, 'sleep', lambda seconds: calls.append(('wait', seconds))):
                self.assertTrue(board.try_connect_wifi(manager, 'ssid', 'password', 2))
            self.assertEqual(len(attempts), 2)
            self.assertIn(('wait', 5), calls)
            self.assertFalse(board.try_connect_wifi(manager, 'ssid', 'password', 0))

    def test_sync_ntp_sets_rtc_and_restores_host(self):
        values = []
        ntp = types.SimpleNamespace(host='original', time=lambda: 0)
        machine = types.SimpleNamespace(Pin=FakePin, RTC=lambda: types.SimpleNamespace(datetime=values.append))
        with patch.dict(sys.modules, {'machine': machine, 'ntptime': ntp}):
            board = load_facade()
            self.assertTrue(board.sync_ntp(utc=8, host='test', max_retries=1))
            self.assertEqual(values, [(1970, 1, 1, 4, 8, 0, 0, 0)])
            self.assertEqual(ntp.host, 'original')
            def fail(): raise OSError('NTP unavailable')
            ntp.time = fail
            with patch.object(time, 'sleep', lambda n: None):
                self.assertFalse(board.sync_ntp(host='test', max_retries=2))
            self.assertEqual(ntp.host, 'original')

    def test_tft_shared_buffer_draw_and_display_lifecycle(self):
        calls = []
        class FrameBuffer:
            def __init__(self, buffer, width, height, format):
                self.storage = buffer
            def fill(self, color):
                calls.append(('fill', color))
            def pixel(self, *args):
                calls.append(('pixel', args))
            def blit(self, *args):
                calls.append(('blit', args))
        class Image:
            def __init__(self, width, height, format):
                self.buffer = bytearray(width * height * 2)
            def bytearray(self):
                return self.buffer
            def draw_string_utf8(self, *args, **kwargs):
                calls.append(('text', args, kwargs))
            def draw_circle(self, *args, **kwargs):
                calls.append(('circle', args, kwargs))
        class LCD:
            def __init__(self, **kwargs):
                calls.append(('open', kwargs))
            def width(self): return 4
            def height(self): return 3
            def write(self, img, **kwargs):
                calls.append(('write', img, kwargs))
            def deinit(self): calls.append(('close',))
        spec = importlib.util.spec_from_file_location('test_mpython_tft', ROOT / 'boards/LABPLUS_LEDONG_MAX_S31/mpython_tft.py')
        tft_module = importlib.util.module_from_spec(spec)
        modules = {'machine': types.SimpleNamespace(Pin=FakePin),
                   'framebuf': types.SimpleNamespace(FrameBuffer=FrameBuffer, RGB565=1),
                   'image': types.SimpleNamespace(Image=Image, RGB565=1),
                   'display': types.SimpleNamespace(Display=LCD)}
        with patch.dict(sys.modules, modules):
            spec.loader.exec_module(tft_module)
            board = load_facade()
            board.TFT_displayer = tft_module.TFT_displayer
            with patch.dict(sys.modules, {'mpython': board}):
                board.screen.clear(123)
                tft = board._tft_owner
                self.assertIs(tft.buffer, tft._image.buffer)
                self.assertIs(tft.storage, tft.buffer)
                tft.DispChar('你好', 1, 2, 0xffff, True)
                tft.fill_circle(1, 1, 1, 7)
                board.screen.show()
                self.assertIn(('fill', 123), calls)
                self.assertIn(('text', (1, 2, '你好'), {'color': 0xffff, 'auto_wrap': True}), calls)
                self.assertIn(('write', tft._image, {'fit': False}), calls)
                class DeflateIO:
                    def __init__(self, stream, format):
                        self.stream = io.BytesIO(zlib.decompress(stream.read()))
                    def read(self, size): return self.stream.read(size)
                    def close(self): self.stream.close()
                def chunk(name, data):
                    return len(data).to_bytes(4, 'big') + name + data + b'\0\0\0\0'
                header = (2).to_bytes(4, 'big') + (1).to_bytes(4, 'big') + bytes((8, 6, 0, 0, 0))
                pixels = bytes((0, 255, 0, 0, 255, 0, 0, 255, 0))
                png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header) + chunk(b'IDAT', zlib.compress(pixels)) + chunk(b'IEND', b'')
                with patch.dict(sys.modules, {'deflate': types.SimpleNamespace(DeflateIO=DeflateIO, ZLIB=1)}):
                    width, height, rgb = tft.decode_png(png)
                self.assertEqual((width, height, rgb), (2, 1, bytearray((0, 248, 123, 0))))
                with self.assertRaises(OSError):
                    board.TFT_displayer()
                board.screen_deinit()
                self.assertEqual(calls[-1], ('close',))
                with self.assertRaises(OSError):
                    tft.show()

    def test_mpython_pin_modes_and_mapping(self):
        class PWM:
            def __init__(self, pin, **kwargs):
                self.pin, self.options = pin, kwargs
                self.closed = False
            def freq(self, value):
                self.options['freq'] = value
            def duty(self, value):
                self.options['duty'] = value
            def deinit(self):
                self.closed = True

        machine = types.SimpleNamespace(Pin=FakePin, PWM=PWM)
        adc = types.SimpleNamespace(read_mv=lambda pin: {42: 1000, 47: 2500}[pin])
        with patch.dict(sys.modules, {'machine': machine, '_ledong_adc': adc}):
            board = load_facade()
            modes = board.PinMode
            for gpio in range(42, 48):
                self.assertEqual(board.MPythonPin(gpio).id, gpio)
            for p in (-1, 21, '0'):
                with self.assertRaises(ValueError):
                    board.MPythonPin(p)
            digital = board.MPythonPin(42, modes.OUT)
            digital.write_digital(1)
            self.assertEqual(digital.Pin.value(), 1)
            with self.assertRaises(TypeError):
                digital.read_digital()
            analog = board.MPythonPin(42, modes.ANALOG)
            self.assertEqual(analog.read_analog_mv(), 1000)
            self.assertEqual(analog.read_analog(), 2048)
            self.assertEqual(board.MPythonPin(47, modes.ANALOG).read_analog(), 4095)
            pwm = board.MPythonPin(43, modes.PWM)
            pwm.write_analog(512, 2000)
            self.assertEqual(pwm.pwm.options, {'freq': 2000, 'duty': 512})
            pwm.deinit()
            self.assertTrue(pwm.pwm.closed)
            with self.assertRaises(ValueError):
                pwm.write_analog(0)
            digital_in = board.MPythonPin(44)
            callback = lambda pin: None
            digital_in.irq(callback)
            self.assertIs(digital_in.Pin.handler, callback)
            digital_in.deinit()
            self.assertIsNone(digital_in.Pin.handler)

    def test_lazy_init_read_reuse_and_deinit(self):
        calls = []
        fake = types.SimpleNamespace(init=lambda *args: calls.append(('init', args)),
                                     read=lambda: (1, 2, 3), deinit=lambda: calls.append(('deinit',)))
        with patch.dict(sys.modules, {'imu': fake}):
            board = load_facade()
            self.assertEqual(calls, [])
            self.assertEqual(board.imu.read(), (1, 2, 3))
            self.assertEqual(board.imu.read(), (1, 2, 3))
            self.assertEqual(calls, [('init', ())])
            board.deinit()
            board.deinit()
            self.assertEqual(calls, [('init', ()), ('deinit',)])

    def test_failed_init_does_not_claim_driver(self):
        calls = []
        def fail(*args):
            raise OSError('missing sensor')
        with patch.dict(sys.modules, {'light': types.SimpleNamespace(init=fail, deinit=lambda: calls.append('deinit'))}):
            board = load_facade()
            with patch.dict(sys.modules, {'mpython': board}):
                with self.assertRaises(OSError):
                    board.light.init()
            board.deinit()
            self.assertEqual(calls, [])

    def test_release_attempts_remaining_devices_and_retries_failure(self):
        calls = []
        def fail():
            calls.append('imu')
            raise OSError('failed')
        imu = types.SimpleNamespace(init=lambda: None, deinit=fail)
        baro = types.SimpleNamespace(init=lambda: None, deinit=lambda: calls.append('barometer'))
        with patch.dict(sys.modules, {'imu': imu, 'barometer': baro}):
            board = load_facade()
            board.imu.init()
            board.barometer.init()
            with self.assertRaises(OSError):
                board.deinit()
            self.assertEqual(calls, ['barometer', 'imu'])
            with self.assertRaises(OSError):
                board.deinit()
            self.assertEqual(calls, ['barometer', 'imu', 'imu'])

    def test_display_and_wifi_are_lazy(self):
        calls = []
        class Display:
            def __init__(self, **kwargs):
                calls.append(('display', kwargs))
            def deinit(self):
                calls.append(('display_deinit',))
        network = types.SimpleNamespace(STA_IF=0, AP_IF=1, WLAN=lambda mode: ('interface', mode))
        with patch.dict(sys.modules, {'display': types.SimpleNamespace(Display=Display), 'network': network}):
            board = load_facade()
            self.assertFalse(hasattr(board, 'display'))
            self.assertEqual(calls, [])
            self.assertIs(board.screen(75), board.screen())
            self.assertEqual(board.wifi().sta, ('interface', 0))
            self.assertEqual(board.wifi().ap, ('interface', 1))
            board.deinit()
            self.assertEqual(calls, [('display', {'backlight': 75}), ('display_deinit',)])

    def test_rfid_forwards_arguments_without_retrying_writes(self):
        calls = []
        def recharge(*args):
            calls.append(args)
            raise OSError('wallet write unverified')
        fake = types.SimpleNamespace(init=lambda: None, uid=lambda: b'1234',
                                     wallet_recharge=recharge, deinit=lambda: None)
        with patch.dict(sys.modules, {'rfid': fake}):
            board = load_facade()
            self.assertEqual(board.rfid.uid(), b'1234')
            with self.assertRaisesRegex(OSError, 'unverified'):
                board.rfid.wallet_recharge(b'1234', 4, b'123456', 5, True)
            self.assertEqual(calls, [(b'1234', 4, b'123456', 5, True)])
            board.deinit()

    def test_extension_compatibility(self):
        board = load_facade()
        self.assertEqual(board.numberMap(12, 10, 0, 0, 100), -20)
        with self.assertRaises(ZeroDivisionError):
            board.numberMap(1, 0, 0, 1, 2)

        class Pin(FakePin):
            def __init__(self, *args, value=0):
                super().__init__(*args)
                self.level = value

        class PWM:
            def __init__(self, pin, **kw):
                self.closed = False

            def freq(self, value):
                self.frequency = value

            def duty_ns(self, value):
                self.pulse = value

            def deinit(self):
                self.closed = True

        bus = types.SimpleNamespace(scan=lambda: [0x55])
        pulses = iter([582, 582, -1, -2])
        machine = types.SimpleNamespace(Pin=Pin, PWM=PWM, I2C=lambda n: bus,
                                        time_pulse_us=lambda *args: next(pulses))
        modules = {'mpython': board, 'machine': machine, 'time': types.SimpleNamespace(sleep_us=lambda n: None)}
        with patch.dict(sys.modules, modules):
            self.assertIs(board.i2c(), bus)
            self.assertEqual(board.i2c.scan(), [0x55])

            def extension(name):
                path = ROOT / 'boards/LABPLUS_LEDONG_MAX_S31' / (name + '.py')
                spec = importlib.util.spec_from_file_location(name, path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                return module

            servo = extension('servo').Servo
            with self.assertRaises(ValueError):
                servo(5)
            motor = servo(42)
            pwm = motor.pwm
            self.assertEqual(motor.pin_id, 42)
            self.assertEqual(pwm.frequency, 50)
            for angle, pulse in [(-1, 750000), (90, 1500000), (181, 2250000)]:
                motor.write_angle(angle)
                self.assertEqual(pwm.pulse, pulse)
            motor.deinit()
            self.assertTrue(pwm.closed)
            with self.assertRaises(ValueError):
                motor.write_angle(10)
            with patch.object(sys, "path", [str(ROOT / "drivers/labplus")] + sys.path):
                sensor = extension('hcsr04').HCSR04
            for pair in [(42, 42), (24, 43), (61, 44)]:
                with self.assertRaises(ValueError):
                    sensor(*pair)
            sonar = sensor(42, 43)
            self.assertAlmostEqual(sonar.distance_cm(), 10)
            self.assertEqual(sonar.distance_mm(), 100)
            for _ in range(2):
                with self.assertRaises(OSError):
                    sonar.distance_cm()
                self.assertEqual(sonar.trigger.value(), 0)

    def test_shared_i2c_and_pin_configuration(self):
        calls = []
        class Pin(FakePin):
            def __init__(self, *args):
                super().__init__(*args)
                calls.append(('pin', args))
        machine = types.SimpleNamespace(Pin=Pin, I2C=lambda *a: calls.append(('i2c', a)) or a)
        with patch.dict(sys.modules, {'machine': machine}):
            board = load_facade()
            self.assertFalse(hasattr(board, 'gpio'))
            self.assertEqual(calls, [('pin', (61, 0, 1))])
            self.assertEqual(board.MPythonPin(42).Pin.args, (42, Pin.IN))
            self.assertEqual(board.MPythonPin(43, pull=2).Pin.args, (43, Pin.IN, 2))
            self.assertEqual(board.i2c(), (0,))

    def test_button_polls_configured_input(self):
        levels = [1]
        calls = []
        class Pin(FakePin):
            def __init__(self, *args):
                super().__init__(*args)
                calls.append(args)
            def value(self):
                return levels[0]
        with patch.dict(sys.modules, {'machine': types.SimpleNamespace(Pin=Pin)}):
            board = load_facade()
            button = board.Button(42)
            self.assertEqual(calls, [(61, Pin.IN, Pin.PULL_UP), (42, Pin.IN, Pin.PULL_UP)])
            self.assertFalse(button.is_pressed())
            levels[0] = 0
            self.assertTrue(button.is_pressed())
            self.assertEqual(button.value(), 0)

    def test_board_button_events_counters_bounce_and_raw_irq(self):
        scheduled = []
        micro = types.SimpleNamespace(schedule=lambda cb, pin: scheduled.append((cb, pin)))
        with patch.dict(sys.modules, {'machine': types.SimpleNamespace(Pin=FakePin), 'micropython': micro}), \
                patch.object(time, 'sleep_ms', lambda ms: None, create=True):
            board = load_facade()
            button = board.button_a
            pin = button._pin
            self.assertEqual(pin.args, (61, FakePin.IN, FakePin.PULL_UP))
            button.event_pressed = lambda p: None
            button.event_released = lambda p: None
            pin.level = 0
            pin.handler(pin)
            pin.handler(pin)  # duplicate edge is not a second press
            self.assertTrue(button.is_pressed())
            self.assertTrue(button.was_pressed())
            self.assertFalse(button.was_pressed())
            self.assertEqual(button.get_presses(), 1)
            self.assertEqual(button.get_presses(), 0)
            self.assertEqual(button.status(), 1)
            pin.level = 1
            pin.handler(pin)
            self.assertEqual(scheduled, [(button.event_pressed, pin), (button.event_released, pin)])
            self.assertEqual(button.status(), 0)
            handler = lambda p: None
            button.irq(handler=handler, trigger=FakePin.IRQ_FALLING)
            self.assertIs(pin.handler, handler)

    def test_reverse_and_bounced_edge(self):
        micro = types.SimpleNamespace(schedule=lambda cb, pin: None)
        with patch.dict(sys.modules, {'machine': types.SimpleNamespace(Pin=FakePin), 'micropython': micro}):
            board = load_facade()
            button = board.Button(43, reverse=True)
            pin = button._pin
            pin.level = 0
            with patch.object(time, 'sleep_ms', lambda ms: setattr(pin, 'level', 1), create=True):
                pin.handler(pin)
            self.assertEqual(button.get_presses(), 0)
            self.assertTrue(button.is_pressed())


if __name__ == '__main__':
    unittest.main()
