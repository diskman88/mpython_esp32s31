# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Drawing helpers for the shared Ledong RGB565 framebuffer."""
import mpython


class UI:
    def __init__(self, display=None):
        self.display = mpython.screen if display is None else display

    def ProgressBar(self, x, y, width, height, progress, color=0xffff):
        if width < 3 or height < 3:
            raise ValueError("bar too small")
        target = self.display
        target.rect(x, y, width, height, color)
        target.fill_rect(x + 1, y + 1, width - 2, height - 2, 0)
        pixels = int((width - 2) * min(100, max(0, progress)) / 100)
        if pixels:
            target.fill_rect(x + 1, y + 1, pixels, height - 2, color)

    def qr_code(self, text, x, y, scale=4):
        from adafruit_miniqr import QRCode
        if not isinstance(scale, int) or scale < 1:
            raise ValueError("positive integer scale required")
        qr = QRCode()
        qr.add_data(text.encode() if isinstance(text, str) else text)
        qr.make()
        size = qr.module_count
        side = (size + 8) * scale
        screen = self.display
        if x < 0 or y < 0 or x + side > screen.lcd_width or y + side > screen.lcd_height:
            raise ValueError("QR code does not fit")
        screen.fill_rect(x, y, side, side, 0xffff)
        for row in range(size):
            for col in range(size):
                if qr.matrix[row, col]:
                    screen.fill_rect(x + (col + 4) * scale, y + (row + 4) * scale, scale, scale, 0)
        return side
