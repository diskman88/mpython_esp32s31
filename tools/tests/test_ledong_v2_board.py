# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0
"""Verify the Ledong V2 expansion board, pin and panel contracts."""
import csv
import json
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import Mock, call, patch

from modules.labplus import stm8

ROOT = Path(__file__).resolve().parents[2]
BOARD = ROOT / "boards/LABPLUS_LEDONG_V2_S3"


class LedongV2Tests(unittest.TestCase):
    def setUp(self):
        self.bus = Mock()
        self.bus.writeto.side_effect = lambda addr, data: len(data)
        machine = Mock()
        machine.I2C.return_value = self.bus
        loaded = patch.dict(sys.modules, {"machine": machine, "stm8": stm8})
        loaded.start()
        self.addCleanup(loaded.stop)
        self.mp = runpy.run_path(str(BOARD / "mpython.py"))
        machine.I2C.assert_not_called()

    def test_speech_uses_filesystem_without_model_partitions(self):
        with (BOARD / "port/partitions-16MiB-esp-vision.csv").open() as f:
            rows = csv.reader(line for line in f if not line.startswith("#") and line.strip())
            layout = {r[0].strip(): (int(r[3], 0), int(r[4], 0)) for r in rows}
        self.assertEqual(set(layout), {"nvs", "phy_init", "factory", "ffat"})
        offset, size = layout["factory"]
        self.assertEqual((offset, size), (0x10000, 6828 * 1024))
        self.assertEqual(layout["ffat"], (offset + size, 16 * 1024 * 1024 - offset - size))

    def test_boot_logo_matches_native_panel(self):
        asset = ROOT / "assets/ledong_v2_boot.jpg"
        self.assertIn(asset.name, (BOARD / "board.cmake").read_text())
        config = (BOARD / "boardconfig.h").read_text()
        self.assertRegex(config, r"ESP_VISION_LCD_BOOT_LOGO\s+\(1\)")
        # Baseline JPEG SOF0 stores precision, height and width in big-endian order.
        image = asset.read_bytes()
        start = image.index(b"\xff\xc0") + 4
        self.assertEqual(image[start:start + 5], b"\x08\x00\xac\x01\x40")

    def test_contacts_and_reservations(self):
        with (BOARD / "port/pins.csv").open() as f:
            pins = {name: int(gpio[4:]) for name, gpio in csv.reader(f)}
        self.assertEqual(pins, self.mp["PIN_MAP"])
        data = json.loads((BOARD / "knowledge/gpio.json").read_text(encoding="utf8"))
        self.assertEqual({p["alternate"]: p["gpio"] for p in data["pins"]}, pins)
        self.assertEqual([pins["P7"], pins["P8"], pins["P9"]], [16, 8, 9])
        self.assertEqual({k for k, v in data["connectors"].items() if "uart" in v["interfaces"]},
                         {"GPIO1/2", "GPIO3/4", "GPIO5/7", "GPIO8/9"})
        for p in data["pins"]:
            if p["reserved"]:
                with self.assertRaises(ValueError):
                    self.mp["_gpio"](p["gpio"])
            else:
                self.assertEqual(self.mp["_gpio"](p["gpio"]), p["gpio"])

    def test_ft6146(self):
        def point(index, slot=0, event=0):
            y = 4000 + index
            return bytes([event << 6, 0, (slot << 4) | (y >> 8), y & 255, 0, 0])

        read = self.bus.readfrom_mem
        for index, key in enumerate("NOHTYP"):
            read.return_value = bytes([0, 1]) + point(index) + bytes(6)
            self.assertEqual(self.mp["touch_keys"](), key)
            self.assertEqual(self.mp["touchpad_" + key.lower()].read(), 1)
        read.assert_called_with(0x38, 1, 14)
        read.return_value = bytes([0, 2]) + point(0) + point(5, 1, 2)
        self.assertEqual(self.mp["touch_keys"](), "PN")
        read.return_value = bytes([0, 1]) + point(0, event=1) + point(5, 1)
        self.assertEqual(self.mp["touch_keys"](), "P")
        read.return_value = bytes(14)
        self.assertEqual(self.mp["touch_keys"](), "")
        read.return_value = bytes(3)
        with self.assertRaises(OSError):
            self.mp["touch_keys"]()

    def test_expansion_controller(self):
        self.bus.readfrom.return_value = (3780).to_bytes(2, "little")
        self.assertEqual(self.mp["battery"].voltage(), 3780)
        motor = self.mp["motor"]
        try:
            motor.set_speed(1, 80)
            motor.set_speed(2, -45)
        finally:
            self.mp["deinit"]()
        self.assertEqual(self.bus.writeto.call_args_list, [
            call(17, bytes([3])), call(17, bytes([1, 80])), call(17, bytes([2, 211])),
            call(17, bytes([1, 0])), call(17, bytes([2, 0]))])
        self.bus.deinit.assert_not_called()

    def test_panel_reset_is_board_specific(self):
        other = ROOT / "boards/LABPLUS_MPYTHON_V3_S3"
        for board in (BOARD, other):
            self.assertIn("platform/jd9853.c", (board / "board.cmake").read_text())
        v2 = (BOARD / "bmgr/setup_device.c").read_text()
        self.assertIn(".device_address = 0x11", v2)
        self.assertIn("command = 0x04", v2)
        self.assertIn("i2c_master_transmit(stm8, &command, 1,", v2)
        self.assertNotIn("i2c_del_master_bus", v2)
        self.assertIn("panel, ledong_panel_reset)", v2)
        self.assertIn("panel, NULL)", (other / "bmgr/setup_device.c").read_text())
        lcd = (ROOT / "platform/jd9853.c").read_text()
        self.assertIn("LCD_CMD_SWRESET", lcd)
        self.assertNotIn("i2c_master", lcd)
