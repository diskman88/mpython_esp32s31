# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""LCD border, color-step, and camera diagnostic for a connected display."""

import display
import image
import time


# Select "border", "alignment", "color", "gradient", "blocks", or "camera".
# Stop with Ctrl-C. For alignment, compare the physical panel with capture screen.
MODE = "border"
# In pattern modes, reuse the display unless testing the reopen path.
REOPEN_DISPLAY = False
# Write the pattern this many times.
# The last image remains on screen until interrupted.
DISPLAY_CYCLES = 6
CYCLE_DELAY_MS = 8000
# First width on the alignment ruler. Set this near the observed shift.
RULER_START = 34


def draw_border(frame):
    width, height = frame.width(), frame.height()
    frame.draw_rectangle(0, 0, width, height, color=(0, 0, 0), fill=True)
    frame.draw_rectangle(0, 0, 48, height, color=(255, 0, 0), fill=True)
    frame.draw_rectangle(width - 48, 0, 48, height, color=(0, 0, 255), fill=True)
    frame.draw_rectangle(0, 0, width, 30, color=(0, 255, 0), fill=True)
    frame.draw_rectangle(0, height - 30, width, 30, color=(255, 255, 255), fill=True)
    frame.draw_string(65, 80, "TOP LEFT", color=(255, 255, 255), scale=2)


def draw_alignment(frame):
    """Measure rightward wrapping in pixels on a 480x854 panel."""
    width, height = frame.width(), frame.height()
    if not 1 <= RULER_START <= 84:
        raise ValueError("RULER_START must be between 1 and 84")
    frame.clear()
    frame.draw_rectangle(0, 0, 72, height, 0xf800, fill=True)
    # The first white bar reaching the physical left edge gives the shift.
    # In a correct frame every white bar remains at the right edge.
    for row in range(16):
        length = RULER_START + row
        y = 74 + 31 * row
        frame.draw_rectangle(width - length, y, length, 25, 0xffff, fill=True)
        frame.draw_string(8, y + 4, str(length), color=0xffff, scale=2)
    # A step at the wrap boundary distinguishes adjacent rows from the same row.
    for y in range(660, 820, 4):
        frame.draw_rectangle(0, y, width, 4, 0xffff if y % 8 else 0x001f, fill=True)


def draw_color_steps(frame):
    width, height = frame.width(), frame.height()
    colors = (
        ("RED", (255, 0, 0)),
        ("GREEN", (0, 255, 0)),
        ("BLUE", (0, 0, 255)),
        ("WHITE", (255, 255, 255)),
        ("YELLOW", (255, 255, 0)),
        ("CYAN", (0, 255, 255)),
        ("MAGENTA", (255, 0, 255)),
    )
    frame.draw_rectangle(0, 0, width, height, color=(0, 0, 0), fill=True)
    for row, (name, color) in enumerate(colors):
        y = row * 80
        frame.draw_rectangle(0, y, 90, 76, color=color, fill=True)
        label_color = (0, 0, 0) if row in (1, 3, 4, 5) else (255, 255, 255)
        frame.draw_string(4, y + 4, name, color=label_color)
        for step in range(16):
            x = 96 + step * (width - 96) // 16
            right = 96 + (step + 1) * (width - 96) // 16
            value = step * 255 // 15
            step_color = tuple(channel * value // 255 for channel in color)
            frame.draw_rectangle(x, y, right - x, 76, color=step_color, fill=True)
    for y in range(568, height, 32):
        for x in range(0, width, 32):
            value = 255 if (x // 32 + (y - 568) // 32) % 2 else 0
            frame.draw_rectangle(x, y, min(32, width - x), min(32, height - y),
                                 color=(value, value, value), fill=True)


def draw_gradient(frame):
    """Draw red, green, blue, and gray rows, each darkest at the left."""
    width, height = frame.width(), frame.height()
    row_height = height // 4
    for row in range(4):
        y = row * row_height
        band_height = height - y if row == 3 else row_height
        for step in range(8):
            x = step * width // 8
            right = (step + 1) * width // 8
            level = (step + 1) * 32 - 1
            color = tuple(level if row == channel or row == 3 else 0 for channel in range(3))
            frame.draw_rectangle(x, y, right - x, band_height, color=color, fill=True)


def draw_color_blocks(frame):
    """Draw red and green above blue and white."""
    width, height = frame.width(), frame.height()
    left_width, top_height = width // 2, height // 2
    right_width, bottom_height = width - left_width, height - top_height
    frame.draw_rectangle(0, 0, left_width, top_height, color=(255, 0, 0), fill=True)
    frame.draw_rectangle(left_width, 0, right_width, top_height, color=(0, 255, 0), fill=True)
    frame.draw_rectangle(0, top_height, left_width, bottom_height, color=(0, 0, 255), fill=True)
    frame.draw_rectangle(left_width, top_height, right_width, bottom_height, color=(255, 255, 255), fill=True)


def run_patterns(draw_pattern):
    lcd = None
    try:
        for cycle in range(DISPLAY_CYCLES):
            if lcd is None:
                lcd = display.Display(backlight=100)
            width, height = lcd.width(), lcd.height()
            if width != 480 or height != 854:
                raise ValueError("This diagnostic expects a 480x854 display")
            frame = image.Image(width, height, image.RGB565)
            draw_pattern(frame)
            if MODE == "alignment":
                label = "OPEN" if REOPEN_DISPLAY else "WRITE"
                frame.draw_string(90, 18, "%s %d" % (label, cycle + 1), color=0xffff, scale=3)
            lcd.write(frame, fit=False)
            print("%s: cycle %d/%d, %dx%d" % (MODE, cycle + 1, DISPLAY_CYCLES, width, height))
            if cycle + 1 == DISPLAY_CYCLES:
                print("Last image held; interrupt to release the display")
                while True:
                    time.sleep_ms(1000)
            time.sleep_ms(CYCLE_DELAY_MS)
            if REOPEN_DISPLAY:
                lcd.deinit()
                lcd = None
    finally:
        if lcd is not None:
            lcd.deinit()


def run_camera():
    import sensor

    lcd = display.Display(backlight=100)
    try:
        sensor.reset()
        sensor.set_pixformat(sensor.RGB565)
        sensor.set_framesize(sensor.QVGA)
        sensor.skip_frames(time=1000)
        print("camera: QVGA RGB565 preview; interrupt to stop")
        while True:
            lcd.write(sensor.snapshot())
            time.sleep_ms(20)
    finally:
        try:
            sensor.shutdown()
        finally:
            lcd.deinit()


PATTERNS = {
    "border": draw_border,
    "alignment": draw_alignment,
    "color": draw_color_steps,
    "gradient": draw_gradient,
    "blocks": draw_color_blocks,
}
if MODE in PATTERNS:
    run_patterns(PATTERNS[MODE])
elif MODE == "camera":
    run_camera()
else:
    raise ValueError("Unknown LCD diagnostic mode")
