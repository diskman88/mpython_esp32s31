# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Exercise WAV and Ogg/Opus recording with a fake audio device and real filesystem files."""

import importlib.util
import sys
import tempfile
import types
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('_audiofile', ROOT / 'modules/_audiofile.py')
audiofile = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audiofile)


class AudioDevice:
    def __init__(self):
        self.mode = None
        self.closed = 0
        self.read_error = False

    def init(self, mode):
        if self.mode:
            raise OSError('device busy')
        self.mode = mode

    def readinto(self, buffer):
        if self.read_error:
            raise OSError('microphone failed')
        buffer[:] = b'\x01\x02\x03\x04' * (len(buffer) // 4)
        return len(buffer)

    def deinit(self):
        self.closed += 1
        self.mode = None


class WavAudioTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = str(Path(self.directory.name) / 'sample.wav')
        self.driver = AudioDevice()
        self.modules = patch.dict(sys.modules, {'audio': self.driver})
        self.modules.start()
        self.addCleanup(self.modules.stop)

    def test_record_creates_valid_wav_and_preserves_existing_file(self):
        self.assertEqual(audiofile.record_wav(self.path, .1), 1600)
        with wave.open(self.path, 'rb') as stream:
            self.assertEqual((stream.getnchannels(), stream.getframerate(), stream.getsampwidth()), (2, 16000, 2))
            self.assertEqual(stream.getnframes(), 1600)
            self.assertEqual(stream.readframes(1), b'\x01\x02\x03\x04')
        original = Path(self.path).read_bytes()
        with self.assertRaises(FileExistsError):
            audiofile.record_wav(self.path, .1)
        self.assertEqual(Path(self.path).read_bytes(), original)
        self.assertEqual(self.driver.closed, 2)

    def test_record_releases_device_on_short_input(self):
        self.driver.readinto = lambda buffer: len(buffer) - 4
        with self.assertRaisesRegex(OSError, 'short audio read'):
            audiofile._record(self.path, .05, 16, 2, 16000)
        self.assertEqual(self.driver.closed, 1)
        with wave.open(self.path, 'rb') as stream:
            self.assertEqual(stream.getnframes(), 0)

    def test_reference_record_defaults_to_mono_and_replaces_file(self):
        Path(self.path).write_bytes(b'old recording')
        self.assertIsNone(audiofile._record(self.path, .1, 16, 1, 16000))
        with wave.open(self.path, 'rb') as stream:
            self.assertEqual((stream.getnchannels(), stream.getframerate()), (1, 16000))
            self.assertEqual(stream.getnframes(), 1600)
            self.assertEqual(stream.readframes(1), b'\x01\x02')

    def test_reference_record_accepts_ogg_extension(self):
        captured = []

        class Encoder:
            def __init__(self, channels):
                self.channels = channels

            def process(self, pcm):
                captured.append(bytes(pcm))
                return b'packet'

            def close(self):
                pass

        class Muxer:
            def __init__(self, channels):
                self.channels = channels

            def write(self, packet):
                return b'page'

            def finish(self):
                return b'end'

            def close(self):
                pass

        ogg_path = self.path[:-4] + '.ogg'
        with patch.dict(sys.modules, {'_audio_codec': types.SimpleNamespace(OpusEncoder=Encoder, OggOpusWriter=Muxer)}):
            self.assertIsNone(audiofile._record(ogg_path, .015, 16, 1, 16000))
        self.assertEqual(Path(ogg_path).read_bytes(), b'pageend')
        self.assertEqual(captured, [b'\x01\x02' * 240 + b'\0' * 1440])

    def test_record_rejects_unsupported_format_before_opening_file(self):
        with self.assertRaises(ValueError):
            audiofile._record(self.path, 1, 16, 1, 8000)
        with self.assertRaises(ValueError):
            audiofile._record(self.path + '.mp3', 1, 16, 1, 16000)
        self.assertFalse(Path(self.path).exists())
        self.assertEqual(self.driver.closed, 0)

    def test_record_keeps_explicitly_initialized_recorder_open(self):
        self.driver.init('record')
        audiofile._record(self.path, .1, 16, 1, 16000, True)
        self.assertEqual(self.driver.mode, 'record')
        self.assertEqual(self.driver.closed, 0)

    def test_invalid_channels_never_open_device(self):
        with self.assertRaises(ValueError):
            audiofile._record(self.path, .1, 16, 3, 16000)
        self.assertFalse(Path(self.path).exists())
        self.assertEqual(self.driver.closed, 0)

    def test_read_failure_releases_device_and_finalizes_partial_wav(self):
        self.driver.read_error = True
        with self.assertRaisesRegex(OSError, 'microphone'):
            audiofile.record_wav(self.path, .1)
        self.assertIsNone(self.driver.mode)
        self.assertEqual(self.driver.closed, 1)
        with wave.open(self.path, 'rb') as stream:
            self.assertEqual(stream.getnframes(), 0)

    def test_opus_record_uses_mono_frames_and_pads_last_frame(self):
        captured = []
        closed = []

        class Encoder:
            def __init__(self, channels):
                self.channels = channels

            def process(self, pcm):
                captured.append(bytes(pcm))
                return b'packet'

            def close(self):
                closed.append('encoder')

        class Muxer:
            def __init__(self, channels):
                self.channels = channels

            def write(self, packet):
                self_packet = packet
                if self_packet != b'packet':
                    raise AssertionError('unexpected packet')
                return b'page'

            def finish(self):
                return b'end'

            def close(self):
                closed.append('muxer')

        with patch.dict(sys.modules, {'_audio_codec': types.SimpleNamespace(OpusEncoder=Encoder, OggOpusWriter=Muxer)}):
            self.assertEqual(audiofile.record_opus(self.path, .075), 1200)
        self.assertEqual(Path(self.path).read_bytes(), b'pagepageend')
        self.assertEqual(len(captured), 2)
        self.assertEqual(captured[0], b'\x01\x02' * 960)
        self.assertEqual(captured[1], b'\x01\x02' * 240 + b'\x00' * 1440)
        self.assertEqual(closed, ['muxer', 'encoder'])
        self.assertEqual(self.driver.closed, 1)

    def test_opus_record_releases_resources_on_read_error(self):
        closed = []

        class Encoder:
            def __init__(self, channels):
                self.channels = channels

            def close(self):
                closed.append('encoder')

        class Muxer:
            def __init__(self, channels):
                self.channels = channels

            def close(self):
                closed.append('muxer')

        self.driver.read_error = True
        with patch.dict(sys.modules, {'_audio_codec': types.SimpleNamespace(OpusEncoder=Encoder, OggOpusWriter=Muxer)}):
            with self.assertRaisesRegex(OSError, 'microphone'):
                audiofile.record_opus(self.path, .1)
        self.assertEqual(closed, ['muxer', 'encoder'])
        self.assertIsNone(self.driver.mode)
        self.assertEqual(self.driver.closed, 1)

    def test_opus_stereo_retains_both_channels_and_pads(self):
        captured = []

        class Encoder:
            def __init__(self, channels):
                self.channels = channels

            def process(self, pcm):
                captured.append((self.channels, bytes(pcm)))
                return b'packet'

            def close(self):
                pass

        class Muxer:
            def __init__(self, channels):
                self.channels = channels

            def write(self, packet):
                return b'page'

            def finish(self):
                return b'end'

            def close(self):
                pass

        with patch.dict(sys.modules, {'_audio_codec': types.SimpleNamespace(OpusEncoder=Encoder, OggOpusWriter=Muxer)}):
            audiofile._record(self.path + '.opus', .015, 16, 2, 16000)
        self.assertEqual(captured, [(2, b'\x01\x02\x03\x04' * 240 + b'\0' * 2880)])


if __name__ == '__main__':
    unittest.main()
