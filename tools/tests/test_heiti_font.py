# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Check the standalone lookup against the glyph order in the supplied font."""
import ctypes
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class Glyph(ctypes.Structure):
    _fields_ = [('bitmap', ctypes.POINTER(ctypes.c_uint8)), ('width', ctypes.c_int),
                ('height', ctypes.c_int), ('x_offset', ctypes.c_int),
                ('y_offset', ctypes.c_int), ('advance', ctypes.c_int)]


class HeitiFontTests(unittest.TestCase):
    def test_standalone_lookup_matches_source_glyphs(self):
        source = (ROOT / 'assets/heiti_22.c').read_text(encoding='utf-8')
        bitmaps = source[source.index('glyph_bitmap[]'):source.index('GLYPH DESCRIPTION')]
        codes = [int(code, 16) for code in re.findall(r'/\* U\+([0-9A-F]+) ', bitmaps)]
        desc = source[source.index('glyph_dsc[]'):source.index('static const uint16_t unicode_list_2')]
        records = re.findall(r'\.bitmap_index = (\d+), \.adv_w = (\d+), \.box_w = (\d+), \.box_h = (\d+), \.ofs_x = (-?\d+), \.ofs_y = (-?\d+)', desc)
        self.assertEqual(len(records), len(codes) + 1)
        with tempfile.TemporaryDirectory() as temp:
            generated, library = Path(temp) / 'font.c', Path(temp) / 'font.so'
            subprocess.run([sys.executable, str(ROOT / 'tools/prepare_heiti_font.py'), str(ROOT / 'assets/heiti_22.c'), str(generated)], check=True)
            subprocess.run(['cc', '-std=c11', '-shared', '-fPIC', '-I', str(ROOT / 'platform'), str(generated), '-o', str(library)], check=True)
            lookup = ctypes.CDLL(str(library)).esp_vision_font_lookup
            lookup.argtypes = [ctypes.c_uint32, ctypes.POINTER(Glyph)]
            lookup.restype = ctypes.c_int
            glyph = Glyph()
            base = None
            for code, record in zip(codes, records[1:]):
                self.assertEqual(lookup(code, ctypes.byref(glyph)), 1, hex(code))
                index, advance, width, height, x, y = map(int, record)
                address = ctypes.addressof(glyph.bitmap.contents)
                if base is None:
                    base = address - index
                self.assertEqual(address - base, index, hex(code))
                self.assertEqual((glyph.width, glyph.height, glyph.x_offset, glyph.y_offset, glyph.advance),
                                 (width, height, x, y, (advance + 8) >> 4), hex(code))
            self.assertEqual(lookup(0x10ffff, ctypes.byref(glyph)), 0)


if __name__ == '__main__':
    unittest.main()
