# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0
"""Exercise Labplus AI Camera 4.0 packets without hardware."""
import json
import unittest
from unittest.mock import patch

from modules.labplus import k230


def short(mode, data=b"", kind=1):
    frame = bytes((187, 170, 1, mode, kind)) + data + bytes(6 - len(data))
    return frame + bytes((sum(frame) & 255,))


def text_frame(mode, text):
    data = text.encode()
    return bytes((187, 170, 2, mode, 1)) + bytes(15) + len(data).to_bytes(2, "big") + data + b"\xab"


class UART:
    def __init__(self):
        self.pending = b""
        self.sent = []
        self.chunk = 4096
        self.reply = True

    def any(self):
        return len(self.pending)

    def read(self, n):
        n = min(n, self.chunk)
        data, self.pending = self.pending[:n], self.pending[n:]
        return data

    def write(self, packet):
        self.sent.append(packet)
        if self.reply and packet[3:5] == b"\x01\xff":
            self.pending += short(1, kind=255)
        return len(packet)


class CameraTests(unittest.TestCase):
    def ticks_ms(self):
        return self.clock

    def sleep_ms(self, ms):
        self.clock += ms

    @staticmethod
    def ticks_diff(end, start):
        return end - start

    def setUp(self):
        self.clock = 0
        clock = patch.object(k230, "time", self)
        clock.start()
        self.addCleanup(clock.stop)
        self.uart = UART()
        self.cam = k230.K230(self.uart)
        self.assertTrue(self.cam.connect())

    def test_handshake_and_mode(self):
        self.assertEqual(self.uart.sent[0], bytes.fromhex("aa bb 01 01 ff 00 00 00 00 00 00 00 00 66"))
        self.cam.set_mode("qrcode")
        self.assertEqual(self.uart.sent[-1], bytes.fromhex("aa bb 01 05 01 00 00 00 00 00 00 00 00 6c"))
        self.uart.reply = False
        with self.assertRaises(OSError):
            self.cam.connect(300)
        with self.assertRaises(RuntimeError):
            self.cam.set_mode("face")

    def test_stream(self):
        self.cam.set_mode("face")
        self.uart.pending = b"noise\xbb" + short(1, kind=255) + short(2) + short(1, b"\xff")
        self.uart.pending += text_frame(1, '{"num":1,"coord_list":[[1,2,3,4]]}')
        self.assertEqual(self.cam.read(20), {})
        self.assertEqual(self.cam.read(), {"num": 1, "coord_list": [[1, 2, 3, 4]]})
        self.clock += 1200
        self.assertIsNone(self.cam.read(10))
        self.assertEqual(self.uart.sent[0], self.uart.sent[-1])

    def test_fragmented_text(self):
        self.cam.set_mode("qrcode")
        self.uart.chunk = 11
        text = "猫" * 682 + "AB"
        self.uart.pending = text_frame(5, text)
        self.assertEqual(self.cam.read(500), {"text": text})

    def test_resync(self):
        self.cam.set_mode("object")
        self.uart.pending = short(2)[:-1] + b"!" + text_frame(2, "bad")[:-1] + b"!"
        self.uart.pending += bytes.fromhex("bb aa 02") + bytes(17) + b"\xff\xff" + short(2, bytes((9, 82, 2)))
        self.assertEqual(self.cam.read(), {"id": 9, "score": 0.82, "num": 2})
        self.uart.pending = text_frame(2, "a" * 128)[:22] + short(2, b"\xff")
        self.assertIsNone(self.cam.read())
        self.clock += 501
        self.assertEqual(self.cam.read(), {})

    def test_options(self):
        self.cam.set_mode("line", {"color": "white"})
        packet = self.uart.sent[-1]
        self.assertEqual(packet[:8], bytes.fromhex("aa bb 02 29 01 00 00 00"))
        self.assertEqual(packet[8], len(packet) - 10)
        self.assertEqual(packet[-1], 171)
        self.assertEqual(json.loads(packet[9:-1]), {"color": "white", "int": True, "zebra": True})
        self.cam.set_mode("color_count", 2)
        self.assertEqual(self.uart.sent[-1][3:6], bytes((29, 1, 2)))
        for args in [("other",), ("color_count", 3), ("line", {"int": "yes"}), ("face", 1)]:
            with self.assertRaises(ValueError):
                self.cam.set_mode(*args)

    def test_change_mode(self):
        self.cam.set_mode("face")
        self.uart.pending = short(1, b"\x02")
        self.cam.set_mode("barcode")
        self.uart.pending += text_frame(23, "['type', '123']")
        self.assertEqual(self.cam.read(), {"text": "['type', '123']"})
        with patch.object(self.uart, "write", return_value=3), self.assertRaises(OSError):
            self.cam.set_mode("person")

    def test_camera_models(self):
        opts = {"kmodel_path": "/data/sign.kmodel", "labels": ["left", "right"]}
        for mode, cmd in (("classify", 32), ("detect", 33)):
            self.cam.set_mode(mode, opts)
            packet = self.uart.sent[-1]
            self.assertEqual(packet[2:5], bytes([2, cmd, 1]))
            self.assertEqual(packet[8], len(packet) - 10)
            self.assertEqual(packet[-1], 0xab)
            self.assertEqual(json.loads(packet[9:-1])["labels"], opts["labels"])
            self.uart.pending = text_frame(cmd, '{"id":0,"results":[1],"score":0.91}')
            self.assertEqual(self.cam.read()["id"], 0)
            for patching in ({"labels": []}, {"kmodel_path": "/flash/x.kmodel"},
                             {"labels": ["猫" * 100]}, {"confidence_threshold": 2}):
                with self.assertRaises(ValueError):
                    self.cam.set_mode(mode, dict(opts, **patching))

    def test_lab_color(self):
        self.cam.set_mode("lab_color", [0, 40, 0, 90, -128, -20])
        self.assertEqual(self.uart.sent[-1][3], 22)
        self.uart.pending = text_frame(22, "[1,2]") + short(22, b"\x00")
        self.assertEqual(self.cam.read(), {"num": 3, "counts": [1, 2]})
        self.assertEqual(self.cam.read(), {"num": 0})
        for option in ([1], [0, 120, 0, 0, 0, 0], [0, 50, 10, 5, 0, 0]):
            with self.assertRaises(ValueError):
                self.cam.set_mode("lab_color", option)
