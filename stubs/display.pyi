# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from typing import Sequence, overload

from image import Image

#: Region of interest tuple: (x, y, w, h).
ROI = tuple[int, int, int, int] | Sequence[int]
Region = tuple[int, int, int, int] | list[int]


#: Read the LCD owner without initializing the panel. Returns "display", "lvgl" or None.
#: A replaceable boot splash counts as None. A separate touch handle may still be active.
def owner() -> str | None: ...


#: ESP32 display object for the board LCD.
class ESP32Display:
    #: Create and initialize the display.
    #: width: requested display width; 0 uses board default.
    #: height: requested display height; 0 uses board default.
    #: refresh: target refresh rate in Hz.
    #: backlight: initial backlight percentage, from 0 to 100.
    def __init__(self, width: int = 0, height: int = 0, refresh: int = 60, *, backlight: int = 100) -> None: ...
    def __del__(self) -> None: ...
    #: Release the display driver resources.
    def deinit(self) -> None: ...
    #: Return the physical display width in pixels.
    def width(self) -> int: ...
    #: Return the physical display height in pixels.
    def height(self) -> int: ...
    #: Clear the display.
    #: display_off: True may turn the panel output off when supported by the board.
    def clear(self, display_off: bool = False) -> None: ...
    #: Get or set backlight brightness.
    #: value: None returns current brightness; otherwise set 0 to 100 percent.
    def backlight(self, value: int | None = None) -> int | None: ...
    #: Draw an image on the display.
    #: image: source image, normally from sensor.snapshot().
    #: x, y: destination top-left position in display pixels.
    #: x_scale, y_scale: optional manual scale factors.
    #: roi: optional source rectangle (x, y, w, h).
    #: fit: True scales the image to fit the display area.
    def write(
        self,
        image: Image,
        *,
        x: int = 0,
        y: int = 0,
        x_scale: float | None = None,
        y_scale: float | None = None,
        roi: ROI | None = None,
        fit: bool = True,
    ) -> None: ...
    #: Copy regions from a display-sized RGB565 image at matching screen coordinates.
    #: Supply one roi or a list or tuple of 1 to 16 regions. Other pixels are preserved.
    #: Each (x, y, w, h) must contain integers and have positive size entirely within the display.
    @overload
    def update(self, image: Image, *, roi: Region, regions: None = None) -> None: ...
    @overload
    def update(self, image: Image, *, roi: None = None, regions: list[Region] | tuple[Region, ...]) -> None: ...


Display = ESP32Display
