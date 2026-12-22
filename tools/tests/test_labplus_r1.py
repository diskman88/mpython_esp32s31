# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""R1 protocol fixtures. Never access a real I2C bus."""
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

DRIVERS = Path(__file__).resolve().parents[2] / 'modules/labplus'


class R1Test(unittest.TestCase):
    def setUp(self):
        self.tx = []
        self.bus = Mock()
        self.bus.writeto.side_effect = self.write
        self.bus.readfrom_mem.return_value = bytes((90, 20))
        self.pins = {'P0': 1, 'P13': 17, 'P14': 18, 'P15': 48, 'P16': 47}
        board = SimpleNamespace(i2c=lambda: self.bus, PIN_MAP=self.pins)
        for context in (patch.dict(sys.modules, microbit=None, mpython=board),
                        patch('os.uname', return_value=SimpleNamespace(machine='LABPLUS_Z20 with ESP32S3'))):
            context.start()
            self.addCleanup(context.stop)
        spec = importlib.util.spec_from_file_location('labplus_R1', DRIVERS / 'labplus_R1.py')
        self.lib = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.lib)
        self.r = self.lib.Robot()
        self.bus.readfrom_mem.assert_called_once_with(0x12, 0, 2)
        self.assertEqual(self.tx, [])

    def write(self, address, data):
        self.assertEqual(address, 0x12)
        self.tx.append(tuple(data))
        return len(data)

    def test_identity_and_arguments(self):
        for data in (b'', bytes((90, 19)), bytes((91, 20))):
            self.bus.readfrom_mem.return_value = data
            with self.assertRaises(OSError):
                self.lib.Robot()
        for fn, args in ((self.r.motor, (2, 10)), (self.r.drive, (10, -101)),
                         (self.r.servo, (1, 181)), (self.r.pid_start, (101,)),
                         (self.r.rgb, (0, 8))):
            with self.assertRaises(ValueError):
                fn(*args)
        self.lib.deinit()
        self.assertEqual(self.tx, [])

    def test_wheels_and_reset(self):
        self.r.motor(1, -40)
        self.r.drive(100, 0)
        self.r.brake()
        self.lib.deinit()
        self.lib.deinit()
        self.assertEqual(self.tx, [(32, 0), (18, 2, 40), (32, 0), (16, 1, 100, 0, 0),
                                   (32, 0), (16, 3, 0, 3, 0), (32, 0), (16, 0, 0, 0, 0)])
        self.bus.deinit.assert_not_called()

    def test_failed_command_still_needs_stop(self):
        self.bus.writeto.side_effect = [2, 1]
        with self.assertRaises(OSError):
            self.r.drive(15, 20)
        self.bus.writeto.side_effect = self.write
        self.lib.deinit()
        self.assertEqual(self.tx[-1], (16, 0, 0, 0, 0))

    def test_pid_and_sensors(self):
        self.r.pid_start()
        self.assertEqual(self.tx[-3:], [(24, 1), (33, 40, 32, 2, 8, 60), (32, 1)])
        self.lib.deinit()
        self.assertEqual(self.tx[-2:], [(32, 0), (16, 0, 0, 0, 0)])
        self.bus.readfrom_mem.side_effect = [bytes((255, 56, 0, 60)), bytes(range(10)),
                                             bytes((31,)), bytes((0, 1, 15, 255)), bytes(range(20))]
        self.assertEqual(self.r.pid_state(), (-200, 60))
        self.assertEqual(self.r.line(), (1, 515, 1029, 1543, 2057))
        self.assertEqual(self.r.line_dig(), 31)
        self.assertEqual(self.r.light(), (1, 4095))
        self.assertEqual(self.r.cal_range()[1][0], 2571)

    def test_chassis_outputs(self):
        self.r.servo(0, 90)
        self.r.servo(1, None)
        self.r.rgb_effect(5)
        self.r.rgb(1, 4)
        self.assertEqual(self.tx, [(20, 90), (21, 255), (96, 5, 25), (22, 1, 4), (96, 0)])

    def test_z20_direct(self):
        sonar, ir, machine, pixels = Mock(), Mock(), Mock(), Mock()
        ir.IRReceiver.return_value.scan.return_value = (True, None, 0, 10, 0x25)
        with patch.dict(sys.modules, hcsr04=sonar, ir_remote=ir, machine=machine, neopixel=pixels), \
                patch('time.sleep_ms', create=True):
            self.r.distance_cm()
            self.assertEqual(self.r.ir_button(), 0x25)
            self.r.beep()
            pixels.NeoPixel.return_value = [(0, 0, 0)] * 4
            with self.assertRaises(ValueError):
                self.r.bottom(4, 0, 0, 0)
        sonar.HCSR04.assert_called_once_with(18, 17)
        ir.IRReceiver.assert_called_once_with(47, extended=True)
        machine.Pin.assert_called_once_with(1, machine.Pin.OUT, value=0)
        machine.PWM.return_value.deinit.assert_called_once()

    def test_microbit(self):
        mb, music = Mock(), Mock()
        mb.i2c.read.return_value = bytes((90, 20))
        with patch.dict(sys.modules, microbit=mb, music=music):
            car = self.lib.Robot()
            mb.i2c.write.assert_called_once_with(18, bytes((0,)))
            mb.i2c.read.assert_called_once_with(18, 2)
            car.motor(0, 10)
            mb.i2c.write.assert_called_with(18, bytes((16, 1, 10)))
            car.stop()
            car.beep()
            music.pitch.assert_called_once_with(880, 150, pin=mb.pin0)

    def test_direct_microbit_pins(self):
        mb, machine = Mock(), Mock()
        mb.i2c.read.return_value = bytes((90, 20))
        machine.time_pulse_us.side_effect = [582, -2]
        with patch.dict(sys.modules, microbit=mb, machine=machine, utime=Mock()):
            for name in ('hcsr04', 'ir_remote'):
                spec = importlib.util.spec_from_file_location(name, DRIVERS / (name + '.py'))
                driver = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(driver)
                sys.modules[name] = driver
            car = self.lib.Robot()
            self.assertEqual(car.distance_cm(), 10)
            mb.pin14.write_digital.assert_called_with(0)
            machine.time_pulse_us.assert_called_with(mb.pin13, 1, 30000)
            self.assertIsNone(car.ir_button())
            machine.time_pulse_us.assert_called_with(mb.pin16, 0, 30000)

    def test_extended_nec_edges(self):
        # P16 falling-edge intervals for 00 BF 05 FA.
        intervals = [13379, 1132, 1138, 1142, 1214, 1058, 1139, 1131, 1146,
                     2248, 2247, 2242, 2252, 2243, 2250, 1134, 2250,
                     2245, 1142, 2248, 1133, 1138, 1142, 1133, 1142,
                     1132, 2252, 1133, 2252, 2242, 2314, 2185, 2248]
        clock = SimpleNamespace(ticks_ms=lambda: 120, ticks_diff=lambda x, y: x - y)
        with patch.dict(sys.modules, machine=Mock(), utime=clock):
            spec = importlib.util.spec_from_file_location('ir_remote', DRIVERS / 'ir_remote.py')
            ir = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(ir)
            pin = Mock()
            rx = ir.IRReceiver(pin, extended=True)
            rx.start_capture()
            tick = 0
            clock.ticks_us = lambda: tick
            for interval in [0] + intervals:
                tick += interval
                rx._edge(pin)
            self.assertEqual(rx.scan()[-1], 5)
            self.assertFalse(rx.scan()[0])
            with self.assertRaises(ValueError):
                rx._accept(0xfb05bf00, 130)
            with self.assertRaises(ValueError):
                ir.IRReceiver(pin)._accept(0xfa05bf00, 130)
            rx.deinit()
            pin.irq.assert_called_with(handler=None)

    def test_remote_map(self):
        rx = Mock(address=0xbf00)
        with patch.dict(sys.modules, ir_remote=SimpleNamespace(IRReceiver=Mock(return_value=rx))):
            spec = importlib.util.spec_from_file_location('r1_remote', DRIVERS / 'r1_remote.py')
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            remote = module.Remote()
            names = list("123456789*0#") + ["UP", "LEFT", "OK", "RIGHT", "DOWN"]
            codes = [0, 1, 2, 4, 5, 6, 8, 9, 10, 12, 13, 14, 17, 20, 21, 22, 25]
            for name, code in zip(names, codes):
                self.assertEqual(module.key_code(name), code)
                rx.scan.return_value = (True, None, 0, 123, code)
                self.assertEqual(remote.read(), name)
            rx.scan.return_value = (True, None, 1, 140, 0)
            self.assertIsNone(remote.read())
            self.assertEqual(remote.read(True), "1")
            rx.address = 0xff00
            self.assertIsNone(remote.read(True))
            remote.deinit()
            rx.deinit.assert_called_once()

    def test_native_capture_while_python_is_busy(self):
        from collections import deque
        queue = deque()
        native = Mock(gpio=47)
        native.pop.side_effect = lambda: queue.popleft() if queue else None
        clock = SimpleNamespace(ticks_ms=lambda: 400, ticks_diff=lambda x, y: x - y)
        machine = Mock()
        machine.Pin.return_value.irq.return_value.trigger.return_value = 0
        board = SimpleNamespace(_gpio=lambda n: n)
        with patch.dict(sys.modules, machine=machine, utime=clock, _ir_edges=native, mpython=board):
            spec = importlib.util.spec_from_file_location('ir_remote', DRIVERS / 'ir_remote.py')
            ir = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(ir)
            rx = ir.IRReceiver(47, extended=True)
            rx.start_capture()
            native.start.assert_called_once_with(47)
            queue.extend([100, 13600, 14725, -1])
            # Three full frames arrive before the application polls.
            for i, key in enumerate((0, 21, 25)):
                raw = 0xbf00 | key << 16 | (key ^ 255) << 24
                start = 20000 + i * 110000
                queue.extend([start, start + 13500])
                for bit in range(32):
                    queue.append(queue[-1] + (2250 if raw & (1 << bit) else 1125))
            self.assertEqual([rx.scan()[-1] for _ in range(3)], [0, 21, 25])
            # A stale repeat must not replay a previous command.
            queue.extend([700000, 711250])
            self.assertFalse(rx.scan()[0])
            rx.deinit()
            rx.deinit()
            native.stop.assert_called_once()
