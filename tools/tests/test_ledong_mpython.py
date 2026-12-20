# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Exercise the board facade with instrumented peripheral drivers."""
import ast
import importlib.util
from pathlib import Path
import sys
import time
import types
import unittest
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


def driver_modules(bus=None, **drivers):
    if bus is None:
        bus = object()
    modules = {'machine': types.SimpleNamespace(Pin=FakePin, I2C=lambda n: bus)}
    def constructor(driver):
        def create(i2c, *args):
            assert i2c is bus
            driver.init(*args)
            if args:
                driver.gain = args[0]
            return driver
        return create
    for name, driver in drivers.items():
        modules[name] = types.SimpleNamespace(**{name.upper(): constructor(driver)})
    return modules


def load_facade():
    spec = importlib.util.spec_from_file_location('ledong_mpython_test', ROOT / 'boards/LABPLUS_LEDONG_MAX_S31/mpython.py')
    module = importlib.util.module_from_spec(spec)
    modules = {'machine': sys.modules.get('machine', types.SimpleNamespace(Pin=FakePin))}
    with patch.dict(sys.modules, modules):
        spec.loader.exec_module(module)
    return module


class BoardFacadeTests(unittest.TestCase):
    def setUp(self):
        ctx = patch.object(sys, "path", [str(ROOT / "modules/labplus")] + sys.path)
        ctx.start()
        self.addCleanup(ctx.stop)

    def test_native_gpio_only(self):
        board = load_facade()
        self.assertEqual(board.PIN_MAP, {
            'P0': 42, 'P1': 43, 'P2': 44, 'P3': 45, 'P4': 46, 'P6': 47,
            'P5': 61, 'P19': 24, 'P20': 25,
        })
        self.assertNotIn('P7', board.PIN_MAP)
        for gpio in range(42, 48):
            self.assertEqual(board._gpio(gpio), gpio)
        for invalid in (0, 1, 5, True, 61, 24, 25, "P0", "PORT2", "GPIO42"):
            with self.assertRaises(ValueError):
                board._gpio(invalid)

    def test_io_examples_and_cleanup(self):
        from unittest.mock import Mock
        machine = Mock()
        machine.ADC.return_value.read_u16.return_value = 32768
        with patch.dict(sys.modules, machine=machine):
            for name in ('AnalogInput', 'DualAnalogInput', 'DigitalInput', 'DigitalOutput', 'PWMOutput'):
                namespace = {}
                exec((ROOT / 'example/labplus/io' / (name + '.py')).read_text(encoding='utf8'), namespace)
                if name == 'AnalogInput':
                    self.assertEqual(namespace['sample'](18), 32768)
                    machine.Pin.assert_called_with(18)
                    machine.ADC.return_value.deinit.assert_called_once()
                elif name == 'DualAnalogInput':
                    self.assertEqual(namespace['sample'](0, 3), (32768, 32768))
                    with self.assertRaises(ValueError):
                        namespace['sample'](3, 3)
                    self.assertEqual(machine.ADC.return_value.deinit.call_count, 3)
                elif name == 'DigitalInput':
                    machine.Pin.return_value.value.return_value = 0
                    self.assertTrue(namespace['sample'](18, 0))
                elif name == 'DigitalOutput':
                    namespace['idle'](18, 0)
                    machine.Pin.assert_called_with(18, machine.Pin.OUT, value=1)
                else:
                    namespace['idle'](18, 500)
                    machine.PWM.assert_called_once_with(machine.Pin.return_value, freq=500, duty_u16=0)

    def test_ledong_display_examples_use_available_modules(self):
        examples = ROOT / 'example/06-Peripherals/01-Display'
        removed = {'framebuf', 'gui', 'lv_gui', 'lv_oled', 'mpython_tft', 'ledong_icons'}
        for path in examples.glob('*.py'):
            with self.subTest(example=path.name):
                tree = ast.parse(path.read_text(encoding='utf-8'))
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        self.assertTrue(removed.isdisjoint(item.name for item in node.names))
                    elif isinstance(node, ast.ImportFrom):
                        self.assertNotIn(node.module, removed)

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
        with patch.dict(sys.modules, driver_modules(stm8=driver)):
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
        modules = driver_modules(bus, qmi8658=imu, mmc5603=magnetic, ltr308=light)
        modules.update(machine=machine, esp32=types.SimpleNamespace(NVS=NVS))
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
                self.assertEqual([c for c in calls if c[0] == 'imu'][:3], [('imu', 'init', ()),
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
                    board.LTR_308ALS(gain=5)
                board.deinit()
                self.assertIn(('light', 'deinit'), calls)
                self.assertIn(('imu', 'deinit'), calls)
                self.assertIn(('magnetometer', 'deinit'), calls)
                board.LTR_308ALS(bus, gain=0).read()
                self.assertIn(('light', 'init', (0,)), calls)
                self.assertTrue(all(entry[1] == (0,) for entry in calls if entry[0] == 'i2c'))

    def test_native_adc_binding(self):
        board = ROOT / 'boards/LABPLUS_LEDONG_MAX_S31/port'
        header = (board / 'mpconfigboard.h').read_text()
        self.assertIn('#define MICROPY_PY_MACHINE_ADC (1)', header)
        self.assertIn('LABPLUS_LEDONG_MAX_S31/machine_adc.c', header)
        adc = (board / 'machine_adc.c').read_text(encoding='utf8')
        for method in ('read', 'read_uv', 'read_u16', 'deinit'):
            self.assertIn('mp_machine_adc_' + method + '(', adc)
        self.assertIn('adc_cali_chan_raw_to_voltage', adc)
        self.assertIn('adc_oneshot_del_unit', adc)

    def test_lazy_init_read_reuse_and_deinit(self):
        calls = []
        fake = types.SimpleNamespace(init=lambda *args: calls.append(('init', args)),
                                     read=lambda: (1, 2, 3), deinit=lambda: calls.append(('deinit',)))
        with patch.dict(sys.modules, driver_modules(qmi8658=fake)):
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
        with patch.dict(sys.modules, driver_modules(ltr308=types.SimpleNamespace(init=fail))):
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
        with patch.dict(sys.modules, driver_modules(qmi8658=imu, spl06=baro)):
            board = load_facade()
            board.imu.init()
            board.barometer.init()
            with self.assertRaises(OSError):
                board.deinit()
            self.assertEqual(calls, ['barometer', 'imu'])
            with self.assertRaises(OSError):
                board.deinit()
            self.assertEqual(calls, ['barometer', 'imu', 'imu'])

    def test_board_does_not_manage_display_or_network(self):
        with patch.dict(sys.modules, {'display': None, 'image': None, 'network': None, 'ntptime': None}):
            board = load_facade()
            for name in ('screen', 'screen_deinit', 'TFT_displayer', 'wifi', 'try_connect_wifi', 'sync_ntp'):
                self.assertFalse(hasattr(board, name), name)
            board.deinit()

    def test_rfid_forwards_arguments_without_retrying_writes(self):
        calls = []
        def recharge(*args):
            calls.append(args)
            raise OSError('wallet write unverified')
        fake = types.SimpleNamespace(uid=lambda: b'1234',
                                     wallet_recharge=recharge, deinit=lambda: None)
        with patch.dict(sys.modules, {'rfid': types.SimpleNamespace(Reader=lambda: fake)}):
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
                path = ROOT / 'modules/labplus' / (name + '.py')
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
            with patch.object(sys, "path", [str(ROOT / "modules/labplus")] + sys.path):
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
            self.assertFalse(hasattr(board, 'MPythonPin'))
            self.assertFalse(hasattr(board, 'PinMode'))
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
