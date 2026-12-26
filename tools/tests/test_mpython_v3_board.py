# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0
"""Verify mPython V3 contacts, lazy access and shared resources."""
import csv
import json
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import MagicMock, patch

BOARD = Path(__file__).resolve().parents[2] / "boards/LABPLUS_MPYTHON_V3_S3"


class MpythonV3Tests(unittest.TestCase):
    def setUp(self):
        self.machine = MagicMock()
        self.neopixel = MagicMock()
        self.light = MagicMock()
        modules = {"machine": self.machine, "neopixel": self.neopixel, "ltr308": self.light}
        with_modules = patch.dict(sys.modules, modules)
        with_modules.start()
        self.addCleanup(with_modules.stop)
        self.board = runpy.run_path(str(BOARD / "mpython.py"))

    def test_contacts(self):
        with (BOARD / "port/pins.csv").open() as stream:
            pins = {label: int(gpio[4:]) for label, gpio in csv.reader(stream)}
        self.assertEqual(pins, self.board["PIN_MAP"])
        contacts = json.loads((BOARD / "knowledge/gpio.json").read_text(encoding="utf8"))["pins"]
        self.assertEqual({p["alternate"]: p["gpio"] for p in contacts}, pins)
        for pin in contacts:
            gpio = pin["gpio"]
            if pin["reserved"]:
                with self.assertRaises(ValueError):
                    self.board["_gpio"](gpio)
            else:
                self.assertEqual(self.board["_gpio"](gpio), gpio)
        config = (BOARD / "port/sdkconfig.s3_mpython_v3").read_text()
        self.assertIn("CONFIG_SPIRAM_MODE_QUAD=y", config)
        self.assertNotIn("CONFIG_SPIRAM_MODE_OCT=y", config)

    def test_inputs(self):
        m = self.machine
        m.Pin.assert_not_called()
        m.Pin.side_effect = lambda gpio: gpio
        for gpio, key in enumerate("python", 9):
            pad = self.board["touchpad_" + key]
            pad.read()
            pad.read()
            m.TouchPad.assert_called_with(gpio)
        self.assertEqual(m.TouchPad.call_count, 6)
        self.board["sound"].read()
        m.ADC.assert_called_once_with(6, atten=m.ADC.ATTN_11DB)

    def test_rgb_and_buzzer(self):
        pin = self.machine.Pin
        self.board["rgb"].fill((0, 8, 0))
        self.board["rgb"].write()
        pin.assert_called_once_with(8, pin.OUT)
        self.neopixel.NeoPixel.assert_called_once_with(pin.return_value, 3)
        self.neopixel.NeoPixel.return_value.write.assert_called_once_with()
        self.board["_prepare_servo"]()
        pin.assert_called_with(21, pin.OUT, value=0)

    def test_shared_bus(self):
        bus = self.machine.I2C
        bus.assert_not_called()
        self.board["light"].read()
        self.board["light"].read()
        bus.assert_called_once_with(0)
        self.light.LTR308.assert_called_once_with(bus.return_value)
        self.board["deinit"]()
        self.light.LTR308.return_value.deinit.assert_called_once_with()
        bus.return_value.deinit.assert_not_called()
