# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
import runpy
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[2]


class FactoryTest(unittest.TestCase):
    def setUp(self):
        self.board = SimpleNamespace(pins_remap_esp32=(42, 43, 44, 45, 46, 61, 47), motor=Mock())
        self.pins = {}
        self.nets = [{42, 43}, {44, 45}, {46, 47}]
        fixture = self

        class Pin:
            IN, OUT, PULL_DOWN, PULL_UP = range(4)

            def __init__(self, number, mode, pull):
                self.number = number
                fixture.pins[number] = self
                self.init(mode, pull)

            def init(self, mode, pull, value=0):
                self.mode, self.pull, self.level = mode, pull, value
                fixture.assertLessEqual(sum(p.mode == self.OUT for p in fixture.pins.values()), 1)

            def value(self, level=None):
                if level is not None:
                    self.level = level
                    return
                for net in fixture.nets:
                    if self.number in net:
                        for p in fixture.pins.values():
                            if p.number in net and p.mode == self.OUT:
                                return p.level
                return int(self.pull == self.PULL_UP)

        for context in (patch.dict(sys.modules, mpython=self.board, machine=SimpleNamespace(Pin=Pin)),
                        patch.object(time, 'sleep_ms', create=True)):
            context.start()
            self.addCleanup(context.stop)
        self.probes = runpy.run_path(str(ROOT / 'tools/ledong-factory/probes.py'))

    def test_board_name(self):
        name = 'LABPLUS_LEDONG_MAX_S31'
        board = ROOT / 'boards' / name
        for path, macro in [(board / 'boardconfig.h', 'ESP_VISION_BOARD_TYPE'),
                            (board / 'port/mpconfigboard.h', 'MICROPY_HW_BOARD_NAME')]:
            self.assertRegex(path.read_text(), rf'#define\s+{macro}\s+"{name}"')
        self.assertIn(f"const board = '{name}'", (ROOT / 'tools/ledong-factory/run.mjs').read_text(encoding='utf8'))

    def test_pairs_and_cleanup(self):
        self.assertEqual(self.probes['loopback']()['directions'], 6)
        for nets in [[{42, 43}, {44, 45}], [{42, 44}, {43, 45}, {46, 47}], [{42, 43, 44, 45}, {46, 47}]]:
            self.nets = nets
            with self.assertRaises(ValueError):
                self.probes['loopback']()
            self.assertTrue(all(pin.mode == pin.IN and pin.pull is None for pin in self.pins.values()))

    def test_motor_stop_on_interrupt(self):
        time.sleep_ms.side_effect = KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            self.probes['motor'](1)
        self.board.motor.set_speed.assert_called_with(1, 0)

    def test_motor_sequence(self):
        self.probes['motor'](2)
        calls = self.board.motor.set_speed.call_args_list
        self.assertEqual([c.args for c in calls], [(2, 40), (2, 0), (2, -40), (2, 0)])
