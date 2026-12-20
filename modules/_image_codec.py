# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Decode PNG and baseline JPEG files or byte buffers to RGB565."""

_MAX_BYTES = 2 * 1024 * 1024


def _check_size(width, height, limit_w, limit_h):
    # Bound decoded storage to one screen, in either orientation.
    if not width or not height or max(width, height) > max(limit_w, limit_h) or width * height > limit_w * limit_h:
        raise ValueError("image exceeds display dimensions")


def decode(source, background, limit_w, limit_h):
    """Decode a path or bytes, blending PNG transparency onto an RGB565 color."""
    if isinstance(source, str):
        with open(source, 'rb') as f:
            f.seek(0, 2)
            size = f.tell()
            if size > _MAX_BYTES:
                raise ValueError("encoded image exceeds 2 MiB")
            f.seek(0)
            source = f.read(size)
    data = memoryview(source)
    if len(data) > _MAX_BYTES:
        raise ValueError("encoded image exceeds 2 MiB")
    if bytes(data[:8]) == b'\x89PNG\r\n\x1a\n':
        return _png(data, background, limit_w, limit_h)
    if bytes(data[:2]) == b'\xff\xd8':
        return _jpeg(data, limit_w, limit_h)
    raise ValueError("expected PNG or JPEG")


def _jpeg(data, limit_w, limit_h):
    import image
    # The native buffer constructor needs dimensions before decoding.
    pos = 2
    while pos < len(data) and data[pos] == 0xff:
        while pos < len(data) and data[pos] == 0xff:
            pos += 1
        if pos + 3 > len(data):
            break
        marker = data[pos]
        pos += 1
        size = int.from_bytes(data[pos:pos + 2], 'big')
        if size < 2 or pos + size > len(data):
            break
        if marker == 0xc2:
            raise NotImplementedError("progressive JPEG is not supported")
        if marker == 0xc0:
            if size < 11 or data[pos + 2] != 8 or size != 8 + 3 * data[pos + 7]:
                break
            height = int.from_bytes(data[pos + 3:pos + 5], 'big')
            width = int.from_bytes(data[pos + 5:pos + 7], 'big')
            _check_size(width, height, limit_w, limit_h)
            if bytes(data[-2:]) != b'\xff\xd9':
                raise ValueError("missing JPEG end marker")
            return image.Image(width, height, image.JPEG, buffer=data).to_rgb565(copy=True)
        if marker in (0xda, 0xd9):
            break
        pos += size
    raise ValueError("invalid or unsupported JPEG header")


def _png(data, background, limit_w, limit_h):
    import image
    import binascii
    import deflate
    import io
    if not 0 <= background <= 0xffff:
        raise ValueError("expected RGB565 background")
    bg_r = (background >> 11) * 255 // 31
    bg_g = ((background >> 5) & 63) * 255 // 63
    bg_b = (background & 31) * 255 // 31
    pos = 8
    compressed = bytearray()
    palette = None
    transparency = None
    width = height = kind = None
    done = False
    while pos + 12 <= len(data):
        size = int.from_bytes(data[pos:pos + 4], 'big')
        end = pos + 12 + size
        if end > len(data):
            raise ValueError("truncated PNG chunk")
        if binascii.crc32(data[pos + 4:end - 4]) != int.from_bytes(data[end - 4:end], 'big'):
            raise ValueError("invalid PNG checksum")
        name = bytes(data[pos + 4:pos + 8])
        if width is None and name != b'IHDR':
            raise ValueError("missing PNG header")
        payload = data[pos + 8:pos + 8 + size]
        if name == b'IHDR':
            if size != 13 or width is not None:
                raise ValueError("invalid PNG header")
            width = int.from_bytes(payload[:4], 'big')
            height = int.from_bytes(payload[4:8], 'big')
            depth, kind, compression, filtering, interlace = payload[8:13]
            _check_size(width, height, limit_w, limit_h)
            if depth != 8 or kind not in (0, 2, 3, 4, 6) or compression or filtering or interlace:
                raise NotImplementedError("PNG requires non-interlaced 8-bit pixels")
        elif name == b'PLTE':
            if not size or size > 768 or size % 3:
                raise ValueError("invalid PNG palette")
            palette = bytes(payload)
        elif name == b'tRNS':
            if kind == 3 and palette and size <= len(palette) // 3:
                transparency = bytes(payload)
            elif (kind == 0 and size == 2) or (kind == 2 and size == 6):
                transparency = tuple(int.from_bytes(payload[i:i + 2], 'big') for i in range(0, size, 2))
            else:
                raise ValueError("invalid PNG transparency")
        elif name == b'IDAT':
            compressed.extend(payload)
        elif name == b'IEND':
            done = size == 0
            break
        elif not name[0] & 32:
            raise ValueError("unknown critical PNG chunk")
        pos = end
    if width is None or not done or not compressed:
        raise ValueError("incomplete PNG")
    if kind == 3 and not palette:
        raise ValueError("invalid PNG palette")
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[kind]
    stride = width * channels
    img = image.Image(width, height, image.RGB565)
    output = img.bytearray()
    previous = bytearray(stride)
    stream = deflate.DeflateIO(io.BytesIO(compressed), deflate.ZLIB)
    try:
        for y in range(height):
            row_data = stream.read(stride + 1)
            if len(row_data) != stride + 1:
                raise ValueError("truncated PNG pixels")
            method = row_data[0]
            if method > 4:
                raise ValueError("invalid PNG filter")
            row = bytearray(row_data[1:])
            for i in range(stride if method else 0):
                left = row[i - channels] if i >= channels else 0
                up = previous[i]
                upper_left = previous[i - channels] if i >= channels else 0
                if method == 1:
                    predictor = left
                elif method == 2:
                    predictor = up
                elif method == 3:
                    predictor = (left + up) // 2
                else:
                    p = left + up - upper_left
                    a, b, c = abs(p - left), abs(p - up), abs(p - upper_left)
                    predictor = left if a <= b and a <= c else (up if b <= c else upper_left)
                row[i] = (row[i] + predictor) & 255
            for x in range(width):
                i = x * channels
                alpha = 255
                if kind == 3:
                    index = row[i]
                    j = index * 3
                    if j + 2 >= len(palette):
                        raise ValueError("PNG palette index out of range")
                    r, g, b = palette[j:j + 3]
                    if transparency is not None and index < len(transparency):
                        alpha = transparency[index]
                elif kind in (0, 4):
                    r = g = b = row[i]
                    if kind == 4:
                        alpha = row[i + 1]
                    elif transparency and row[i] == transparency[0]:
                        alpha = 0
                else:
                    r, g, b = row[i:i + 3]
                    if kind == 6:
                        alpha = row[i + 3]
                    elif transparency == (r, g, b):
                        alpha = 0
                if alpha != 255:
                    inverse = 255 - alpha
                    r = (r * alpha + bg_r * inverse + 127) // 255
                    g = (g * alpha + bg_g * inverse + 127) // 255
                    b = (b * alpha + bg_b * inverse + 127) // 255
                color = ((r & 0xf8) << 8) | ((g & 0xfc) << 3) | (b >> 3)
                j = (y * width + x) * 2
                output[j] = color & 255
                output[j + 1] = (color >> 8) & 255
            previous = row
    finally:
        stream.close()
    return img
