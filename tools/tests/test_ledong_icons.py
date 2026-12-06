# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Validate the shipped icon archive and the TFT's PNG decoding path."""
import binascii
import importlib.util
import io
from pathlib import Path
import struct
import sys
import types
import unittest
from unittest.mock import patch
import zlib

ROOT = Path(__file__).resolve().parents[2]


class DeflateIO:
    def __init__(self, stream, format):
        self.stream = io.BytesIO(zlib.decompress(stream.read()))
    def read(self, size):
        return self.stream.read(size)
    def close(self):
        self.stream.close()


class LedongIconTests(unittest.TestCase):
    def test_all_icon_data_and_decoding(self):
        data = (ROOT / 'assets/ledong_icons.dat').read_bytes()
        magic, count = struct.unpack_from('<4sI', data)
        self.assertEqual((magic, count), (b'EVIC', 74))
        base = 8 + count * 8
        entries = [struct.unpack_from('<II', data, 8 + i * 8) for i in range(count)]
        self.assertEqual(entries[0][0], 0)
        self.assertEqual(entries[-1][0] + entries[-1][1], len(data) - base)
        for previous, current in zip(entries, entries[1:]):
            self.assertEqual(previous[0] + previous[1], current[0])
        icons = [data[base + offset:base + offset + size] for offset, size in entries]
        def png_for_id(index):
            return icons[index] if 0 <= index < len(icons) else None
        fake_framebuf = types.SimpleNamespace(FrameBuffer=type('FrameBuffer', (), {}), RGB565=1)
        fake_image = types.SimpleNamespace(RGB565=1)
        fake_deflate = types.SimpleNamespace(DeflateIO=DeflateIO, ZLIB=1)
        with patch.dict(sys.modules, {'framebuf': fake_framebuf, 'image': fake_image,
                                      'deflate': fake_deflate, '_ledong_icons': types.SimpleNamespace(png=png_for_id)}):
            spec = importlib.util.spec_from_file_location('ledong_tft_icons_test', ROOT / 'boards/LABPLUS_LEDONG_MAX_S31/mpython_tft.py')
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            tft = module.TFT_displayer.__new__(module.TFT_displayer)
            tft.lcd_width, tft.lcd_height, tft._background = 480, 800, 0
            for index, png in enumerate(icons):
                with self.subTest(icon=index):
                    self.assertEqual(png[:8], b'\x89PNG\r\n\x1a\n')
                    pos = 8
                    while pos < len(png):
                        length = struct.unpack_from('>I', png, pos)[0]
                        chunk = png[pos + 4:pos + 8 + length]
                        crc = struct.unpack_from('>I', png, pos + 8 + length)[0]
                        self.assertEqual(binascii.crc32(chunk) & 0xffffffff, crc)
                        pos += 12 + length
                    self.assertEqual(pos, len(png))
                    width, height, pixels = tft.decode_png_internal(index)
                    self.assertEqual((width, height), struct.unpack_from('>II', png, 16))
                    self.assertEqual(len(pixels), width * height * 2)
            self.assertIsNone(tft.decode_png_internal(-1))
            self.assertIsNone(tft.decode_png_internal(74))


if __name__ == '__main__':
    unittest.main()
