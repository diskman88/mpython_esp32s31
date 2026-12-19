# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Experimental Ledong Max S31 LVGL display and touch integration."""

def init() -> None:
    """Initialize the board display and touchscreen for LVGL."""
    ...

def flush() -> bool:
    """Offer the latest completed LVGL frame to preview consumers on Ledong Max S31.

    Call from the main loop after init(). False means no completed frame yet.
    True does not guarantee delivery. Raises OSError for invalid use or a preview error.
    """
    ...

def deinit() -> None:
    """Release the display, touchscreen, and LVGL port resources."""
    ...
