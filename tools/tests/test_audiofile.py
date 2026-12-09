# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Exercise WAV streaming with a fake audio device and real filesystem files."""

import importlib.util
import struct
import sys
import tempfile
import types
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('_audiofile', ROOT / 'boards/LABPLUS_LEDONG_MAX_S31/_audiofile.py')
audiofile = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audiofile)


class AudioDevice:
    def __init__(self):
        self.mode = None
        self.closed = 0
        self.output = bytearray()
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

    def write(self, buffer):
        self.output.extend(buffer)
        return len(buffer)

    def volume(self, value):
        self.level = value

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

    def test_play_mono_duplicates_channels_and_skips_unknown_chunks(self):
        samples = b'\x01\x02\x03\x04'
        fmt = struct.pack('<HHIIHH', 1, 1, 16000, 32000, 2, 16)
        chunks = b'JUNK' + struct.pack('<I', 3) + b'abc\0' + b'fmt ' + struct.pack('<I', 16) + fmt
        chunks += b'data' + struct.pack('<I', len(samples)) + samples
        Path(self.path).write_bytes(b'RIFF' + struct.pack('<I', len(chunks) + 4) + b'WAVE' + chunks)
        self.assertEqual(audiofile.play_wav(self.path, volume=40), 2)
        self.assertEqual(self.driver.output, b'\x01\x02\x01\x02\x03\x04\x03\x04')
        self.assertEqual(self.driver.level, 40)
        self.assertEqual(self.driver.closed, 1)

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

    def test_invalid_or_truncated_file_never_opens_audio(self):
        Path(self.path).write_bytes(audiofile._header(16) + b'\0' * 4)
        with self.assertRaisesRegex(ValueError, 'truncated'):
            audiofile.play_wav(self.path)
        self.assertIsNone(self.driver.mode)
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
