# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""Ledong Max 480×854 touchscreen preview. Z20 has no onboard camera."""
import time

import lpui as ui
from lpui.camera import CameraView
from lpui.graphics import Canvas


def _title(page):
    mark = page.add(Canvas(20, 20, 48, 48)).image
    ui.box(mark, 13, 6, 22, 10, ui.MINT, 4)
    ui.box(mark, 1, 12, 46, 30, ui.MINT, 7)
    mark.draw_circle(24, 26, 11, color=ui.BG, fill=True)
    mark.draw_circle(24, 26, 6, color=ui.MINT, fill=True)
    mark.draw_circle(39, 18, 2, color=ui.BG, fill=True)
    page.add(ui.Label(82, 18, 170, 52, "相机预览"))
    page.add(ui.Label(256, 18, 204, 52, "LEDONG MAX", ui.MUTED, "right", 2))


def _controls(page, sensor):
    rows = []
    for y, title, read, write in (
        (550, "水平镜像", sensor.get_hmirror, sensor.set_hmirror),
        (632, "垂直翻转", sensor.get_vflip, sensor.set_vflip),
    ):
        row = page.add(ui.Label(24, y, 340, 70, title))
        switch = page.add(ui.Switch(404, y + 23, read()))
        rows.append((row, switch, write))
    return rows


def _contains(widget, x, y):
    return widget.x <= x < widget.x + widget.w and widget.y <= y < widget.y + widget.h


def preview(screen, touch, sensor):
    page = ui.Page()
    _title(page)
    view = page.add(CameraView(16, 88, 448, 336, sensor.snapshot, interval=80))
    state = page.layer().add(ui.Badge(30, 102, 94, 34, "LIVE", ui.MINT, ui.BG, 2))
    page.add(ui.Label(20, 438, 244, 34, "%dx%d" % (sensor.width(), sensor.height()), ui.MUTED, scale=2))
    page.add(ui.Badge(328, 438, 136, 34, "RGB565", scale=2))
    rate = page.add(ui.Label(20, 480, 168, 52, "-- FPS", ui.MINT, scale=2))
    history = page.add(ui.Sparkline(196, 489, 264, 34, capacity=30))
    rows = _controls(page, sensor)
    hold = page.add(ui.Badge(16, 734, 280, 80, "暂停预览", ui.ACCENT, ui.BG))
    close = page.add(ui.Badge(312, 734, 152, 80, "退出"))
    screen.show(page)
    pressed = False
    start, frames = time.ticks_ms(), 0
    while True:
        now = time.ticks_ms()
        points = touch.read()
        # One action per touch. Ignore multi-touch until all fingers lift.
        if len(points) == 1 and not pressed:
            x, y = points[0]
            if _contains(close, x, y):
                return
            if _contains(hold, x, y):
                if view.paused:
                    view.resume()
                    state.bg, state.text, hold.text = ui.MINT, "LIVE", "暂停预览"
                else:
                    view.pause()
                    state.bg, state.text, hold.text = ui.ACCENT, "HOLD", "继续预览"
                rate.text = "-- FPS"
                start, frames = now, view.frames
            for row, switch, write in rows:
                if 16 <= x < 464 and row.y <= y < row.y + row.h:
                    write(not switch.checked)
                    switch.toggle()
        pressed = bool(points)
        elapsed = time.ticks_diff(now, start)
        if not view.paused and elapsed >= 1000:
            fps = (view.frames - frames) * 1000 / elapsed
            rate.text = "%.1f FPS" % fps
            history.push(fps)
            start, frames = now, view.frames
        screen.update(now)
        time.sleep_ms(12)


def main():
    import lcd_touch
    import sensor

    with ui.Screen() as screen:
        if (screen.width, screen.height) != (480, 854):
            raise ValueError("camera dashboard requires a 480x854 Ledong Max display")
        touch = lcd_touch.Touch()
        try:
            sensor.reset()
            sensor.set_pixformat(sensor.RGB565)
            sensor.set_framesize(sensor.QVGA)
            sensor.skip_frames(time=500)
            preview(screen, touch, sensor)
        finally:
            try:
                sensor.shutdown()
            finally:
                touch.deinit()


if __name__ == "__main__":
    main()
