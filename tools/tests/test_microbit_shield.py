# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Check the edge connector shield without moving a motor."""
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]


class ShieldTest(unittest.TestCase):
    def setUp(self):
        self.writes = []
        self.fail = False
        bus = SimpleNamespace(writeto=self.write)
        for context in (patch.dict(sys.modules, microbit=None, mpython=SimpleNamespace(i2c=lambda: bus)),
                        patch('os.uname', return_value=SimpleNamespace(machine='LABPLUS_Z20 with ESP32S3'))):
            context.start()
            self.addCleanup(context.stop)
        spec = importlib.util.spec_from_file_location('microbit_shield', ROOT / 'modules/labplus/microbit_shield.py')
        self.shield = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.shield)
        self.motor = self.shield.motor
        self.assertEqual(self.writes, [])

    def write(self, address, data):
        self.writes.append((address, tuple(data)))
        return 1 if self.fail and data[0] == 1 else len(data)

    def test_motor_only_protocol(self):
        self.assertEqual((self.shield.M1, self.shield.M2), (1, 2))
        self.motor.set_speed(self.shield.M1, 100)
        self.motor.set_speed(self.shield.M2, -100)
        self.motor.stop(1)
        self.shield.deinit()
        self.shield.deinit()
        self.assertEqual(self.writes, [(17, (1, 100)), (17, (2, 156)), (17, (1, 0)), (17, (2, 0))])

    def test_invalid_commands_do_not_write(self):
        for number, speed in [(True, 10), (0, 0), (3, 1), (1, -101), (2, 101), (2, False), (1, 1.2)]:
            with self.assertRaises(ValueError):
                self.motor.set_speed(number, speed)
        self.assertEqual(self.writes, [])

    def test_short_write_and_stop_retry(self):
        self.fail = True
        with self.assertRaises(OSError):
            self.motor.set_speed(1, 50)
        self.motor.set_speed(2, 50)
        with self.assertRaises(OSError):
            self.shield.deinit()
        self.assertEqual(self.writes[-2:], [(17, (1, 0)), (17, (2, 0))])
        self.fail = False
        self.shield.deinit()
        self.assertEqual(self.writes[-1], (17, (1, 0)))

    def test_microbit_native_write(self):
        board = SimpleNamespace(i2c=SimpleNamespace(write=self.write))
        with patch.dict(sys.modules, microbit=board):
            self.motor.set_speed(2, -1)
            self.motor.stop()
        self.assertEqual(self.writes, [(17, (2, 255)), (17, (1, 0)), (17, (2, 0))])

    def test_s31_never_receives_a_shield_command(self):
        with patch('os.uname', return_value=SimpleNamespace(machine='LABPLUS_LEDONG_MAX_S31 with ESP32S31')):
            with self.assertRaises(RuntimeError):
                self.motor.set_speed(1, 50)
        self.assertEqual(self.writes, [])


if __name__ == '__main__':
    unittest.main()
