# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0
"""Check Ledong accessory framing without accessing real peripherals."""
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]


def driver(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'modules/labplus' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Bus:
    def __init__(self):
        self.writes = []
        self.data = b''

    def writeto(self, address, data):
        self.writes.append((address, bytes(data)))

    def write(self, data):
        self.writes.append(data)
        return len(data)

    def any(self):
        return len(self.data)

    def read(self, size=128):
        data, self.data = self.data[:size], self.data[size:]
        return data

    def readline(self):
        return self.read()

    def readfrom(self, address, size):
        return self.read(size)


class LedongTest(unittest.TestCase):
    def test_directory(self):
        entries = [p['path'] for f in (ROOT / 'knowledge/modules').glob('*/module.json')
                   for p in json.loads(f.read_text(encoding='utf8')).get('products', [])]
        self.assertEqual(len(set(entries)), 58)
        self.assertTrue(all(path.startswith(("传感器类/", "执行器类/", "探究类/", "通讯类/")) for path in entries))
        self.assertEqual(len(entries), len(set(entries)))

    def test_motor(self):
        bus = Bus()
        motor = driver('encoder_motor').EncoderMotor(bus)
        self.assertFalse(bus.writes)
        with self.assertRaises(ValueError):
            motor.move(101, 0)
        motor.move(-1, 80)
        motor.turn_angle(3, 50, 300)
        motor.stop()
        self.assertEqual(bus.writes, [(18, bytes([2, 255, 80])), (18, bytes([3, 50, 44, 1])), (18, b'\x01')])

    def test_display(self):
        bus = Bus()
        digits = driver('ledong_digits').Digits
        digits(bus, 'TM1650').show(1234)
        self.assertEqual([a for a, _ in bus.writes], [36, 52, 53, 54, 55])
        digits(bus, 'HT16K33').show(0)
        self.assertEqual(bus.writes[-1][1][7], 252)

    @patch('time.sleep_ms', create=True)
    def test_rgb_and_audio(self, sleep):
        bus = Bus()
        bus.data = bytes([3, 255, 0, 0, 0, 254, 1])
        self.assertEqual(driver('ledong_color').Color(bus).read(), (255, 127, 0))
        driver('ledong_mp3').MP3(bus).stop()
        self.assertEqual(bus.writes[-1], bytes([126, 3, 171, 174, 239]))
        driver('csk6011a').SpeechSynthesis(bus).play(b'OK')
        self.assertEqual(bus.writes[-1], b'\xfd\x00\x04\x01\x00OK')
        bus.data = b'123\r\n'
        self.assertEqual(driver('asrpro').ASRPRO(bus).read(), 123)

    def test_dust(self):
        bus = Bus()
        dc = driver('dc01').DC01(bus)
        bus.data = b'\xa5\x01\x02\x00\xa5'
        self.assertIsNone(dc.read())
        bus.data = bytes([1, 2, 0x28])
        self.assertEqual(dc.read(), 52)

    def test_delvebit(self):
        bus = Bus()
        sensor = driver('delvebit').DelveBit(109, bus)
        bus.data = b'\xff\x9c\xff\x9c'
        self.assertEqual(sensor.read_raw(), b'\xff\x9c')
        self.assertEqual(sensor.common_measure(), -1)
