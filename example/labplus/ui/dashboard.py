# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0
"""Resolution-aware dashboard. No camera, touch or physical keys required."""
import time

import lpui as ui


def dashboard(screen):
    try:
        import _lpui
    except ImportError:
        _lpui = None
    page = ui.Page()
    cols = 2 if screen.width >= max(300, screen.height) else 1
    rows = 2 if cols == 2 else 3
    size = "%dx%d" % (screen.width, screen.height)
    for i, text in enumerate(("LPUI", size)):
        rect = screen.grid(cols, rows, i % cols, i // cols, margin=8, gap=6)
        if _lpui is None:
            page.add(ui.Badge(*rect, text, scale=2))
        else:
            color = (27, 142, 146) if i == 0 else (84, 92, 196)
            page.add(ui.Card(*rect, color, 16, gradient=(28, 35, 76), alpha=235, shadow=5))
            page.add(ui.Label(*rect, text, align="center", scale=2))
    rect = screen.grid(cols, rows, 0, rows - 1, colspan=cols, margin=8, gap=6)
    x, y, w, h = rect
    bar = page.add(ui.ProgressBar(x, y + (h - 12) // 2, w, 12))
    screen.show(page)
    return bar


if __name__ == "__main__":
    with ui.Screen() as screen:
        bar = dashboard(screen)
        while True:
            screen.update()
            time.sleep_ms(100)
            bar.value = (bar.value + 1) % 101
