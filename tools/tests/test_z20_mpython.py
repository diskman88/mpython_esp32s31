# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Exercise the Z20 edge connector, buttons and sensor drivers."""
import csv
import errno
import importlib.util
from pathlib import Path
import struct
import sys
import time
import unittest
from unittest.mock import Mock, call, patch

ROOT = Path(__file__).resolve().parents[2]
BOARD = ROOT / "boards/LABPLUS_Z20"


class Z20Tests(unittest.TestCase):
    def setUp(self):
        self.registers = {}
        self.bus = Mock()
        self.bus.readfrom_mem.side_effect = self.read_register
        self.machine = Mock()
        self.machine.I2C.return_value = self.bus
        self.enterContext(patch.dict(sys.modules, machine=self.machine))
        self.enterContext(patch.object(sys, "path", [str(ROOT / "modules/labplus")] + sys.path))
        self.wait = self.enterContext(patch.object(time, "sleep_ms", create=True))
        spec = importlib.util.spec_from_file_location("z20", BOARD / "mpython.py")
        self.board = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.board)

    def read_register(self, address, register, size):
        data = self.registers.get((address, register))
        if data is None:
            raise OSError(errno.ENODEV)
        self.assertEqual(len(data), size)
        return data

    def test_servo_quiets_buzzer_before_enabling_pwm(self):
        with patch.dict(sys.modules, mpython=self.board):
            spec = importlib.util.spec_from_file_location("servo", ROOT / "modules/labplus/servo.py")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            with self.assertRaises(ValueError):
                module.Servo(21)
            self.machine.Pin.assert_not_called()
            self.machine.PWM.assert_not_called()
            arm = module.Servo(self.board.PIN_MAP["P0"])
            self.machine.assert_has_calls([
                call.Pin(21, self.machine.Pin.OUT, value=0),
                call.Pin(1),
                call.PWM(self.machine.Pin.return_value, freq=50, duty=0),
            ])
            arm.write_angle(90)
            arm.pwm.duty_ns.assert_called_once_with(1500000)
            arm.deinit()
            self.machine.PWM.return_value.deinit.assert_called_once_with()
            self.assertEqual(self.machine.Pin.call_count, 2)

    def test_pin_labels_and_active_low_buttons(self):
        self.machine.Pin.assert_not_called()
        self.machine.unique_id.return_value = b"\x00\x1a\xff"
        self.assertEqual(self.board.uuid(), "001AFF")
        labels = list(range(12)) + [13, 14, 15, 16, 19, 20]
        gpios = (1, 2, 3, 4, 5, 0, 7, 8, 15, 16, 6, 46, 17, 18, 48, 47, 43, 44)
        self.assertEqual(self.board.PIN_MAP, dict(zip(("P%d" % i for i in labels), gpios)))
        with (BOARD / "port/pins.csv").open() as f:
            aliases = {name: int(pin.removeprefix("GPIO")) for name, pin in csv.reader(f)}
        self.assertEqual(aliases, self.board.PIN_MAP)
        self.assertEqual(self.board.BUZZER_PIN, 21)
        self.assertEqual(self.board.IMU_INT_PIN, 45)
        self.assertEqual(self.board._gpio(1), 1)
        for pin in ("P1", True, 0, 46, 21, 43, 44, 13):
            with self.assertRaises(ValueError):
                self.board._gpio(pin)
        pin = self.machine.Pin
        pin.return_value.value.side_effect = [0, 1, 0]
        self.assertTrue(self.board.button_a.is_pressed())
        self.assertEqual(self.board.button_a.status(), 0)
        self.assertTrue(self.board.button_b.is_pressed())
        self.assertEqual(pin.call_args_list, [call(0, pin.IN, pin.PULL_UP), call(46, pin.IN, pin.PULL_UP)])
        self.machine.I2C.assert_not_called()

    def test_motion_and_magnetic_share_bus_without_releasing_it(self):
        self.board.deinit()
        self.machine.I2C.assert_not_called()
        self.registers = {
            (0x18, 1): b"\x6a", (0x18, 4): b"\x20",
            (0x18, 0x0c): struct.pack(">hhhhhh", 8192, 0, -8192, -16384, 8192, 0),
            (0x30, 0x39): b"\x10", (0x30, 0x18): b"\x40", (0x30, 0): bytes.fromhex("80007fff800a10f000"),
        }
        for _ in range(2):
            self.assertEqual(self.board.imu.read(), (9.807, 0, -9.807, -125, 62.5, 0))
        self.wait.assert_called_once_with(250)
        self.assertEqual(self.bus.writeto_mem.call_args_list, [
            call(0x18, 0x04, b"\x70"),
            call(0x18, 0x41, b"\x01"), call(0x18, 0x40, b"\xa9"),
            call(0x18, 0x43, b"\x03"), call(0x18, 0x42, b"\xa8"), call(0x18, 0x7d, b"\x06"),
        ])
        self.registers[0x30, 0x18] = b"\x10"
        self.board.magnetometer.init()
        self.registers[0x30, 0x18] = b"\x50"
        self.assertEqual(self.board.magnetometer.read(), (0.00625, -0.00625, 1))
        self.assertEqual(self.machine.I2C.call_args_list, [call(0), call(0)])
        self.bus.writeto_mem.reset_mock()
        self.board.deinit()
        self.board.deinit()
        self.assertFalse(self.board.imu.initialized)
        self.assertEqual(self.bus.writeto_mem.call_args_list, [
            call(0x30, 0x1b, b"\x00"), call(0x18, 0x7d, b"\x00")])
        self.bus.deinit.assert_not_called()

    def test_failed_shutdown_still_stops_imu_and_allows_retry(self):
        self.registers = {(0x18, 1): b"\x6a", (0x18, 4): b"\x50",
                          (0x30, 0x39): b"\x10", (0x30, 0x18): b"\x10"}
        self.board.imu.init()
        self.board.magnetometer.init()
        self.bus.writeto_mem.side_effect = [OSError("NACK"), None, None]
        with self.assertRaisesRegex(OSError, "NACK"):
            self.board.deinit()
        self.assertFalse(self.board.imu.initialized)
        self.assertTrue(self.board.magnetometer.initialized)
        self.board.deinit()
        self.assertFalse(self.board.magnetometer.initialized)

    def test_wrong_ids_and_timeouts_never_trigger_configuration(self):
        self.registers = {(0x18, 1): b"\x01"}
        with self.assertRaisesRegex(OSError, "SC7U22 ID mismatch"):
            self.board.imu.read()
        self.bus.readfrom_mem.side_effect = OSError(errno.ETIMEDOUT)
        with self.assertRaises(OSError) as raised:
            self.board.imu.read()
        self.assertEqual(raised.exception.args[0], errno.ETIMEDOUT)
        self.assertFalse(self.board.imu.initialized)
        self.bus.writeto_mem.assert_not_called()
