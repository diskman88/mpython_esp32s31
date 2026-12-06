# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""mPython-style display backed by the board display and a shared RGB565 image."""
import framebuf
import image


class TFT_displayer(framebuf.FrameBuffer):
    def __init__(self, backlight=100):
        import mpython
        if mpython._tft_owner is not None:
            raise OSError("TFT display already in use")
        opened = mpython._display is None
        lcd = mpython._open_display(backlight)
        try:
            self.lcd_width = lcd.width()
            self.lcd_height = lcd.height()
            self._image = image.Image(self.lcd_width, self.lcd_height, image.RGB565)
            self.buffer = self._image.bytearray()
            super().__init__(self.buffer, self.lcd_width, self.lcd_height, framebuf.RGB565)
        except Exception:
            if opened:
                mpython.screen_deinit()
            raise
        self._lcd = lcd
        self._background = 0
        self._closed = False
        mpython._tft_owner = self

    def background_color(self, color=None):
        if color is None:
            return self._background
        self._background = color

    def clear(self, color=None):
        if color is not None:
            self._background = color
        self.fill(self._background)

    def show(self):
        if self._closed:
            raise OSError("TFT display is deinitialized")
        self._lcd.write(self._image, fit=False)

    def deinit(self):
        import mpython
        if not self._closed:
            self._closed = True
            if mpython._tft_owner is self:
                mpython._tft_owner = None
                mpython.screen_deinit()

    def circle(self, x, y, radius, color):
        self._image.draw_circle(x, y, radius, color=color)

    def fill_circle(self, x, y, radius, color):
        self._image.draw_circle(x, y, radius, color=color, fill=True)

    def quarter_circle(self, x, y, radius, mask, color):
        self._image.draw_circle_quadrants(x, y, radius, mask, color=color)

    drawCircleHelper = quarter_circle

    def triangle(self, x0, y0, x1, y1, x2, y2, color):
        self._image.draw_triangle(x0, y0, x1, y1, x2, y2, color=color)

    def fill_triangle(self, x0, y0, x1, y1, x2, y2, color):
        self._image.draw_triangle(x0, y0, x1, y1, x2, y2, color=color, fill=True)

    def round_rect(self, x, y, width, height, radius, color):
        self._image.draw_rounded_rectangle(x, y, width, height, radius, color=color)

    RoundRect = round_rect

    def dispChar(self, text, x, y, color=0xffff, auto_wrap=False):
        self._image.draw_string_utf8(x, y, text, color=color, auto_wrap=auto_wrap)

    DispChar = dispChar

    def _mono2rgb65(self, bitmap, width, height, color=0xffff):
        buf = bytearray(width * height * 2)
        result = framebuf.FrameBuffer(buf, width, height, framebuf.RGB565)
        result.fill(self._background)
        row_bytes = (width + 7) // 8
        for row in range(height):
            for col in range(width):
                index = row * row_bytes + col // 8
                if index < len(bitmap) and bitmap[index] & (0x80 >> (col & 7)):
                    result.pixel(col, row, color)
        return result

    def DispChar_font(self, font, text, x, y, color=0xffff, auto_wrap=False):
        digiface = hasattr(font, 'fon_type') and font.fon_type() == 'DIGIFACE'
        shifted = False
        for char in text:
            bitmap, height, width = font.get_ch(char)
            if digiface and char == '1':
                x += width // 2
                shifted = True
            elif digiface and shifted:
                x -= width // 2
                shifted = False
            if x > self.lcd_width - width:
                if not auto_wrap:
                    return
                x = 0
                y += height + 5
            if y > self.lcd_height - height:
                return
            glyph = self._mono2rgb65(bitmap, width, height, color)
            self.blit(glyph, x, y)
            x += width

    def bitmap(self, x, y, buffer, width, height, key=-1):
        source = framebuf.FrameBuffer(buffer, width, height, framebuf.RGB565)
        self.blit(source, x, y, key)

    def draw_image(self, source, x=0, y=0):
        if isinstance(source, str):
            source = image.Image(source)
        self._image.draw_image(source, x, y)

    def decode_png(self, buffer):
        # Common non-interlaced 8-bit PNGs; stream decompression a row at a time.
        import deflate
        import io
        data = memoryview(buffer)
        if bytes(data[:8]) != b'\x89PNG\r\n\x1a\n':
            raise ValueError("invalid PNG signature")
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
            name = bytes(data[pos + 4:pos + 8])
            payload = data[pos + 8:pos + 8 + size]
            if name == b'IHDR':
                if size != 13 or width is not None:
                    raise ValueError("invalid PNG header")
                width = int.from_bytes(payload[:4], 'big')
                height = int.from_bytes(payload[4:8], 'big')
                depth, kind, compression, filtering, interlace = payload[8:13]
                if not width or not height or width > self.lcd_width or height > self.lcd_height:
                    raise ValueError("PNG exceeds display dimensions")
                if depth != 8 or kind not in (0, 2, 3, 4, 6) or compression or filtering or interlace:
                    raise NotImplementedError("PNG requires non-interlaced 8-bit pixels")
            elif name == b'PLTE':
                palette = bytes(payload)
            elif name == b'tRNS':
                transparency = bytes(payload)
            elif name == b'IDAT':
                compressed.extend(payload)
            elif name == b'IEND':
                done = True
                break
            pos = end
        if width is None or not done or not compressed:
            raise ValueError("incomplete PNG")
        if kind == 3 and (not palette or len(palette) % 3):
            raise ValueError("invalid PNG palette")
        channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[kind]
        stride = width * channels
        output = bytearray(width * height * 2)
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
                for i in range(stride):
                    left = row[i - channels] if i >= channels else 0
                    up = previous[i]
                    upper_left = previous[i - channels] if i >= channels else 0
                    if method == 1:
                        predictor = left
                    elif method == 2:
                        predictor = up
                    elif method == 3:
                        predictor = (left + up) // 2
                    elif method == 4:
                        p = left + up - upper_left
                        a, b, c = abs(p - left), abs(p - up), abs(p - upper_left)
                        predictor = left if a <= b and a <= c else (up if b <= c else upper_left)
                    else:
                        predictor = 0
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
                        elif transparency is not None and len(transparency) == 2 and row[i] == int.from_bytes(transparency, 'big'):
                            alpha = 0
                    else:
                        r, g, b = row[i:i + 3]
                        if kind == 6:
                            alpha = row[i + 3]
                        elif transparency is not None and len(transparency) == 6 and (r, g, b) == (int.from_bytes(transparency[0:2], 'big'), int.from_bytes(transparency[2:4], 'big'), int.from_bytes(transparency[4:6], 'big')):
                            alpha = 0
                    color = ((r & 0xf8) << 8) | ((g & 0xfc) << 3) | (b >> 3) if alpha else self._background
                    j = (y * width + x) * 2
                    output[j] = color & 255
                    output[j + 1] = (color >> 8) & 255
                previous = row
        finally:
            stream.close()
        return width, height, output

    def decode_png_internal(self, icon_id):
        import _ledong_icons
        png = _ledong_icons.png(icon_id)
        return None if png is None else self.decode_png(png)
