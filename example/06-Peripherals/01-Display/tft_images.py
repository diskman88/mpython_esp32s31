# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

# Ledong Max S31: framebuf blit, raw bitmap, image.Image and PNG decoding.
import framebuf
import image
from mpython import screen, screen_deinit
import time

# A complete 2x2 RGBA PNG, embedded so no external image file is required.
PNG = (b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x02\x00\x00\x00\x02'
       b'\x08\x06\x00\x00\x00r\xb6\r$\x00\x00\x00\x12IDATx\x9cc\xf8\xcf\xc0'
       b'\xf0\x1f\x0c\x814\x18\x00\x00I\xc8\t\xf7\xf9\xab\xb6\r'
       b'\x00\x00\x00\x00IEND\xaeB`\x82')

try:
    screen.clear(0x0000)
    screen.DispChar("图片与缓冲区", 20, 10, 0xffff)

    # Create a separate RGB565 framebuffer; black is the transparent key.
    sprite_buffer = bytearray(64 * 64 * 2)
    sprite = framebuf.FrameBuffer(sprite_buffer, 64, 64, framebuf.RGB565)
    sprite.fill(0x0000)
    sprite.fill_rect(8, 8, 48, 48, 0xf800)
    sprite.ellipse(32, 32, 20, 20, 0xffe0, True)
    screen.fill_rect(20, 50, 80, 80, 0x001f)
    screen.blit(sprite, 28, 58, 0x0000)
    screen.bitmap(120, 58, sprite_buffer, 64, 64)

    # A two-color palette converts a monochrome framebuffer to RGB565.
    mono_buffer = bytearray(32 * 32 // 8)
    mono = framebuf.FrameBuffer(mono_buffer, 32, 32, framebuf.MONO_HLSB)
    mono.fill(0)
    mono.fill_rect(4, 4, 24, 24, 1)
    palette_buffer = bytearray(4)
    palette = framebuf.FrameBuffer(palette_buffer, 2, 1, framebuf.RGB565)
    palette.pixel(0, 0, 0x001f)
    palette.pixel(1, 0, 0xffff)
    screen.blit(mono, 330, 58, -1, palette)

    # image.Image uses the same RGB565 color format as the screen buffer.
    picture = image.Image(80, 64, image.RGB565)
    picture.draw_rectangle(0, 0, 80, 64, color=0x07e0, fill=True)
    picture.draw_line(0, 0, 79, 63, color=0xffff, thickness=3)
    screen.draw_image(picture, 220, 58)
    # To screen a supported image file instead, use:
    # screen.draw_image("/flash/example.bmp", 20, 380)

    width, height, pixels = screen.decode_png(PNG)
    screen.bitmap(20, 165, pixels, width, height)
    # Enlarge the four decoded pixels so they are visible on the LCD.
    for y in range(height):
        for x in range(width):
            offset = (y * width + x) * 2
            color = pixels[offset] | (pixels[offset + 1] << 8)
            screen.fill_rect(40 + x * 32, 155 + y * 32, 32, 32, color)

    # Built-in icon IDs are 0..73; an unknown ID returns None.
    icon = screen.decode_png_internal(0)
    if icon is not None:
        icon_width, icon_height, icon_pixels = icon
        screen.bitmap(160, 155, icon_pixels, icon_width, icon_height)
    screen.DispChar("透明 blit / 位图 / 图像 / PNG / 图标", 20, 250, 0xffff, True)
    screen.show()
    while True:
        time.sleep_ms(100)
finally:
    screen_deinit()
