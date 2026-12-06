# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Streaming PCM WAV recording and playback using the board audio device."""

import struct

_RATE = 16000
_CHUNK = 2048


def _record(file_name, record_time, bits_per_sample, channels, sampleRate, device_open=False):
    """Implement audio.record with the board's fixed capture format."""
    if bits_per_sample != 16 or sampleRate != _RATE:
        raise ValueError('recording requires 16-bit samples at 16000 Hz')
    extension = file_name.rsplit('.', 1)[-1].lower()
    if extension == 'wav':
        record_wav(file_name, record_time, overwrite=True, channels=channels, _device_open=device_open)
    elif extension in ('opus', 'ogg'):
        record_opus(file_name, record_time, overwrite=True, channels=channels, _device_open=device_open)
    else:
        raise ValueError('recording requires a .wav or .opus file')


def _header(data_size, channels=2):
    return struct.pack('<4sI4s4sIHHIIHH4sI', b'RIFF', 36 + data_size,
                       b'WAVE', b'fmt ', 16, 1, channels, _RATE, _RATE * channels * 2,
                       channels * 2, 16, b'data', data_size)


def _read_exact(stream, size):
    data = stream.read(size)
    if data is None or len(data) != size:
        raise ValueError('truncated WAV file')
    return data


def _wav_info(stream):
    header = _read_exact(stream, 12)
    magic, riff_size, kind = struct.unpack('<4sI4s', header)
    if magic != b'RIFF' or kind != b'WAVE' or riff_size < 4:
        raise ValueError('not a RIFF WAV file')
    end = 8 + riff_size
    stream.seek(0, 2)
    if stream.tell() < end:
        raise ValueError('truncated WAV file')
    stream.seek(12)
    fmt = None
    data_pos = None
    data_size = None
    while stream.tell() + 8 <= end:
        chunk_id, size = struct.unpack('<4sI', _read_exact(stream, 8))
        start = stream.tell()
        padded_end = start + size + (size & 1)
        if padded_end > end:
            raise ValueError('invalid WAV chunk length')
        if chunk_id == b'fmt ':
            if fmt is not None or size < 16:
                raise ValueError('invalid WAV format chunk')
            fmt = struct.unpack('<HHIIHH', _read_exact(stream, 16))
        elif chunk_id == b'data':
            if data_pos is not None:
                raise ValueError('multiple WAV data chunks')
            data_pos, data_size = start, size
        stream.seek(padded_end)
    if stream.tell() != end or fmt is None or data_pos is None:
        raise ValueError('incomplete WAV file')
    encoding, channels, rate, byte_rate, alignment, bits = fmt
    if (encoding != 1 or channels not in (1, 2) or rate != _RATE or bits != 16 or
            alignment != channels * 2 or byte_rate != rate * alignment or data_size % alignment):
        raise ValueError('WAV must be 16 kHz, 16-bit PCM, mono or stereo')
    stream.seek(data_pos)
    return channels, data_size


def record_wav(path, seconds, *, overwrite=False, channels=2, _device_open=False):
    """Record 16 kHz PCM to a WAV file and return the frame count."""
    if not isinstance(seconds, (int, float)) or not 0 < seconds <= (0xffffffff - 36) // (_RATE * 4):
        raise ValueError('invalid recording duration')
    if not isinstance(overwrite, bool):
        raise TypeError('overwrite must be a bool')
    if channels not in (1, 2):
        raise ValueError('channels must be 1 or 2')
    frames = int(seconds * _RATE)
    if not frames:
        raise ValueError('recording is shorter than one frame')
    import audio
    if not _device_open:
        audio.init('record')
    try:
        with open(path, 'wb' if overwrite else 'xb') as stream:
            if stream.write(_header(0, channels)) != 44:
                raise OSError('short WAV header write')
            buffer = bytearray(_CHUNK)
            view = memoryview(buffer)
            remaining = frames * 4
            written = 0
            try:
                while remaining:
                    size = min(remaining, _CHUNK)
                    part = view[:size]
                    if audio.readinto(part) != size:
                        raise OSError('short audio read')
                    if channels == 1:
                        mono = bytearray(size // 2)
                        for i in range(size // 4):
                            mono[2 * i] = part[4 * i]
                            mono[2 * i + 1] = part[4 * i + 1]
                        part = mono
                    if stream.write(part) != len(part):
                        raise OSError('short WAV write')
                    written += len(part)
                    remaining -= size
            finally:
                stream.seek(0)
                if stream.write(_header(written, channels)) != 44:
                    raise OSError('short WAV header write')
        return written // (channels * 2)
    finally:
        if not _device_open:
            audio.deinit()


def record_opus(path, seconds, *, overwrite=False, channels=1, _device_open=False):
    """Record 16 kHz Ogg/Opus, returning the number of captured frames.

    The final 60 ms codec frame is zero-padded when necessary.
    """
    if not isinstance(seconds, (int, float)) or not 0 < seconds <= (0xffffffff - 60) / 1000:
        raise ValueError('invalid recording duration')
    if not isinstance(overwrite, bool):
        raise TypeError('overwrite must be a bool')
    if channels not in (1, 2):
        raise ValueError('channels must be 1 or 2')
    frames = int(seconds * _RATE)
    if not frames:
        raise ValueError('recording is shorter than one frame')
    import audio
    import _audio_codec
    if not _device_open:
        audio.init('record')
    try:
        with open(path, 'wb' if overwrite else 'xb') as stream:
            encoder = _audio_codec.OpusEncoder(channels)
            try:
                muxer = _audio_codec.OggOpusWriter(channels)
                try:
                    stereo = bytearray(3840)
                    mono = bytearray(1920)
                    view = memoryview(stereo)
                    remaining = frames
                    while remaining:
                        count = min(remaining, 960)
                        size = count * 4
                        if audio.readinto(view[:size]) != size:
                            raise OSError('short audio read')
                        if channels == 1:
                            for i in range(count):
                                mono[2 * i] = stereo[4 * i]
                                mono[2 * i + 1] = stereo[4 * i + 1]
                            for i in range(count * 2, len(mono)):
                                mono[i] = 0
                            pcm = mono
                        else:
                            for i in range(size, len(stereo)):
                                stereo[i] = 0
                            pcm = stereo
                        chunk = muxer.write(encoder.process(pcm))
                        if chunk and stream.write(chunk) != len(chunk):
                            raise OSError('short Opus write')
                        remaining -= count
                    chunk = muxer.finish()
                    if chunk and stream.write(chunk) != len(chunk):
                        raise OSError('short Opus write')
                finally:
                    muxer.close()
            finally:
                encoder.close()
        return frames
    finally:
        if not _device_open:
            audio.deinit()


def play_wav(path, *, volume=50):
    """Play 16 kHz mono or stereo, 16-bit PCM WAV; return input frames."""
    if not isinstance(volume, int) or not 0 <= volume <= 100:
        raise ValueError('volume must be between 0 and 100')
    import audio
    with open(path, 'rb') as stream:
        channels, remaining = _wav_info(stream)
        frames = remaining // (channels * 2)
        audio.init('play')
        try:
            audio.volume(volume)
            while remaining:
                size = min(remaining, _CHUNK if channels == 2 else _CHUNK // 2)
                chunk = _read_exact(stream, size)
                if channels == 1:
                    stereo = bytearray(size * 2)
                    for i in range(0, size, 2):
                        j = i * 2
                        stereo[j] = stereo[j + 2] = chunk[i]
                        stereo[j + 1] = stereo[j + 3] = chunk[i + 1]
                    chunk = stereo
                if audio.write(chunk) != len(chunk):
                    raise OSError('short audio write')
                remaining -= size
        finally:
            audio.deinit()
    return frames
