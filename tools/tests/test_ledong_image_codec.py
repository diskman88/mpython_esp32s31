# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Test shared RGB565 decoding with the native JPEG boundary mocked."""
import binascii
import importlib.util
import io
from pathlib import Path
import struct
import sys
import tempfile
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


def chunk(name, payload):
    return struct.pack('>I', len(payload)) + name + payload + struct.pack('>I', binascii.crc32(name + payload))


def png(rows, width=1, height=1, kind=6, extra=b'', interlace=0):
    header = struct.pack('>IIBBBBB', width, height, 8, kind, 0, 0, interlace)
    data = zlib.compress(rows)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header) + extra +
            chunk(b'IDAT', data[:3]) + chunk(b'IDAT', data[3:]) + chunk(b'IEND', b''))


class Image:
    def __init__(self, w, h, fmt, buffer=None):
        self.width, self.height, self.format = w, h, fmt
        self.data = buffer if buffer is not None else bytearray(w * h * 2)

    def bytearray(self):
        return self.data

    def to_rgb565(self, *, copy):
        return self.width, self.height, self.format, bytes(self.data), copy


class ImageCodecTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = ROOT / 'modules/_image_codec.py'
        spec = importlib.util.spec_from_file_location('image_codec', source)
        cls.codec = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.codec)

    def setUp(self):
        modules = patch.dict(sys.modules, {
            'image': types.SimpleNamespace(Image=Image, RGB565=1, JPEG=2),
            'deflate': types.SimpleNamespace(DeflateIO=DeflateIO, ZLIB=1),
        })
        modules.start()
        self.addCleanup(modules.stop)

    def decode(self, source, background=0):
        return self.codec.decode(source, background, 480, 854)

    def test_board_dimensions_limit_both_orientations_and_pixel_count(self):
        data = png(bytes(9), width=2)
        for w, h in ((2, 1), (1, 2)):
            self.codec.decode(data, 0, w, h)
        with self.assertRaises(ValueError):
            self.codec.decode(data, 0, 1, 1)
        with self.assertRaises(ValueError):
            self.codec.decode(png(bytes(18), width=2, height=2), 0, 1, 3)

    def test_paths_buffers_and_alpha(self):
        data = png(bytes([0, 255, 0, 0, 255, 255, 0, 0, 128, 255, 0, 0, 0]), width=3)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'no_extension'
            path.write_bytes(data)
            for source in (str(path), data, bytearray(data), memoryview(data)):
                img = self.decode(source, background=0x001f)
                self.assertEqual(img.format, 1)
                self.assertEqual(img.bytearray(), struct.pack('<HHH', 0xf800, 0x800f, 0x001f))

    def test_png_filters(self):
        # The two grayscale pixels increase by 8 on every row.
        rows = bytes([0, 8, 16, 1, 16, 8, 2, 8, 8, 3, 20, 8, 4, 8, 8])
        expected = [(v >> 3) * 2049 + (v >> 2) * 32 for v in (8, 16, 16, 24, 24, 32, 32, 40, 40, 48)]
        img = self.decode(png(rows, 2, 5, 0))
        self.assertEqual(img.bytearray(), struct.pack('<10H', *expected))

    def test_palette_grayscale_and_truecolor(self):
        palette = chunk(b'PLTE', b'\xff\x00\x00\x00\xff\x00') + chunk(b'tRNS', b'\x00')
        for data in (png(b'\0\0\1', 2, kind=3, extra=palette),
                     png(b'\0\xff\0\0\0\xff\0', 2, kind=2, extra=chunk(b'tRNS', b'\0\xff\0\0\0\0'))):
            self.assertEqual(self.decode(data, 31).bytearray(), b'\x1f\0\xe0\x07')
        for data in (png(b'\0\xff\0', kind=4), png(b'\0\xff', kind=0, extra=chunk(b'tRNS', b'\0\xff'))):
            self.assertEqual(self.decode(data, 31).bytearray(), b'\x1f\0')

    def test_reject_bad_data(self):
        valid = png(b'\0\0\0\0\0')
        for data in (b'', b'GIF89a', valid[:-1], valid[:-1] + b'\0', png(b'', 855),
                     png(b'', 640, 641), png(b'\0'), png(b'\5\0\0\0\0'), png(b'\0\1', kind=3)):
            with self.assertRaises(ValueError):
                self.decode(data)
        with self.assertRaises(NotImplementedError):
            self.decode(png(b'', interlace=1))
        with patch.object(self.codec, '_MAX_BYTES', 8):
            with self.assertRaises(ValueError):
                self.decode(valid)

    def test_jpeg_header_dispatch(self):
        # A header fixture exercises the call boundary, not native entropy decoding.
        prefix = b'\xff\xd8\xff\xe0\0\4AB\xff\xff'
        frame = b'\xc0\0\x0b\x08\0\x10\0\x20\x01\x01\x11\0'
        data = prefix + frame + b'\xff\xd9'
        self.assertEqual(self.decode(data), (32, 16, 2, data, True))
        with self.assertRaises(NotImplementedError):
            self.decode(data.replace(b'\xc0', b'\xc2'))
        for invalid in (prefix, data[:-1], prefix + b'\xc0\0\1', data.replace(b'\0\x20', b'\x04\0')):
            with self.assertRaises(ValueError):
                self.decode(invalid)
