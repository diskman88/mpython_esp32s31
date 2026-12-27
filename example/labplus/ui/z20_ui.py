# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0
"""Z20 LPUI demo. Use firmware with the lpui package. Hold B for the menu."""

import errno
import os
import time

import lpui as ui
from mpython import button_a, button_b


def footer(page, a, b):
    page.add(a)
    page.add(b)


def left(text, click, hold=None, repeat=None):
    return ui.Button(12, 196, 142, 36, "A", text, click, hold, repeat, ui.PANEL, ui.INK)


def right(text, click, hold=None):
    return ui.Button(166, 196, 142, 36, "B", text, click, hold)


def export_csv(table):
    # Exclusive creation also protects files created from the USB host.
    for number in range(1, 1000):
        path = "/sheet%03d.csv" % number
        try:
            stream = open(path, "x")
        except OSError as exc:
            if exc.errno != errno.EEXIST:
                raise
            continue
        with stream:
            table.write_csv(stream)
        return path
    raise ValueError("all export names are taken")


class Demo:
    def __init__(self, screen):
        self.screen = screen
        self.menu = ui.Page()
        self.message = self.menu.add(ui.Label(12, 4, 296, 30, "应用菜单", ui.MINT))
        self.options = self.menu.add(ui.Menu(12, 40, 296, 148, (
            "电子表格", "导入 CSV", "导出 CSV", "显示设置", "专注计时"
        ), row_height=37))
        move = lambda: self.options.move(1)
        footer(self.menu, left("下一项", move, move, move), right("选择", self.choose))
        self._settings()
        self._sheet()
        self._timer()
        self.show_sheet()

    def show_menu(self):
        self.message.text = "应用菜单"
        self.options.selected = 0
        self.screen.show(self.menu)

    def choose(self):
        option = self.options.selected
        try:
            if option == 1:
                self.pick_file()
                return
            elif option == 2:
                self.message.text = "已保存 " + export_csv(self.table)
                self.options.selected = 0
                return
            elif option == 3:
                self.screen.show(self.settings)
                return
            elif option == 4:
                self.screen.show(self.timer)
                return
        except (OSError, ValueError) as exc:
            print("CSV", exc)
            self.message.text = "检查存储" if option == 1 else "保存失败，检查存储"
            return
        self.show_sheet()

    def pick_file(self):
        names = sorted(name for name in os.listdir("/")
                       if not name.startswith(".") and name.lower().endswith(".csv"))
        if not names:
            self.message.text = "根目录没有 CSV 文件"
            return
        page = ui.Page()
        heading = page.add(ui.Label(12, 4, 296, 30, "载入将替换当前表格", ui.ACCENT))
        files = page.add(ui.Menu(12, 40, 296, 148, names, row_height=37))

        def load():
            try:
                with open("/" + files.item) as stream:
                    self.table.load_csv(stream)
            except (OSError, ValueError) as exc:
                print("CSV", exc)
                heading.text = "导入失败，长按B返回"
                return
            self.show_sheet()

        move = lambda: files.move(1)
        footer(page, left("下一项", move, move, move), right("载入", load, self.show_menu))
        self.screen.show(page)

    def _sheet(self):
        page = self.sheet = ui.Page()
        self.address = page.add(ui.Badge(12, 5, 56, 27, "A1", ui.MINT, ui.BG, 2))
        self.heading = page.add(ui.Label(75, 4, 90, 29, "电子表格"))
        self.trend = page.add(ui.Sparkline(166, 10, 36, 16, capacity=26))
        self.hint = page.add(ui.Label(204, 4, 108, 29, "长按B菜单", ui.MUTED, "right"))
        self.table = page.add(ui.Table(12, 39, 296, 150, [
            [82, 95, 76, 88, 92, 85], [90, 87, 93, 81, 86, 96],
            [75, 89, 92, 97, 85, 90], [88, 72, 85, 94, 89, 92],
            [96, 91, 80, 86, 93, 98], [84, 78, 95, 89, 82, 97],
        ], row_height=25))
        self.editor = ui.Page()
        self.field = self.editor.add(ui.Label(12, 8, 296, 28, "", ui.MINT))
        self.preview = self.editor.add(ui.Label(12, 46, 296, 32, ""))
        self.character = self.editor.add(ui.Badge(133, 90, 54, 40, "", ui.PANEL, ui.ACCENT, 2))
        self.editor.add(ui.Label(12, 149, 296, 30, "长按A删除  长按B确认", ui.MUTED, "center"))
        footer(self.editor, left("换字符", self.cycle, self.erase), right("添加", self.append, self.commit))
        self.a = left("下一列", self.advance, self.down, self.repeat)
        self.b = right("编辑", self.edit, self.finish)
        footer(page, self.a, self.b)

    def show_sheet(self):
        self.editing = False
        self.heading.text, self.hint.text = "电子表格", "长按B菜单"
        self.a.text, self.b.text = "下一列", "编辑"
        self.table.color = (ui.MINT, ui.ACCENT, (171, 165, 255))[self.palette.selected]
        self.address.bg = self.trend.color = self.table.color
        self.refresh_cell()
        self.screen.show(self.sheet)

    def refresh_cell(self, row_changed=True):
        table = self.table
        self.address.scale = 1 if len(table.address) > 3 else 2
        self.address.text = table.address
        if not row_changed:
            return
        # Only show a chart for rows consisting entirely of numbers.
        self.trend.visible = False
        if self.graph.checked:
            try:
                values = [int(table.get_cell(table.row, i)) for i in range(table.shape[1])]
                if any(abs(v) > 1000000000 for v in values):
                    return
            except ValueError:
                return
            self.trend.set_values(values)
            self.trend.visible = True

    def advance(self):
        if self.editing:
            self.adjust(-1)
        else:
            self.table.move(columns=1)
            self.refresh_cell(row_changed=False)

    def down(self):
        if self.editing:
            self.adjust(-1)
        else:
            self.table.move(rows=1)
            self.refresh_cell()

    def repeat(self):
        if self.auto.checked:
            self.down()

    def edit(self):
        if self.editing:
            self.adjust(1)
            return
        value = self.table.value
        if len(value) > 8 or not value.lstrip("-").isdigit() or "-" in value[1:]:
            self.draft = value
            self.show_draft()
            self.cursor = 0
            self.character.text = self.CHARS[0]
            self.screen.show(self.editor)
            return
        self.number = int(value)
        self.editing = True
        self.a.text, self.b.text = "减一", "加一"
        self.hint.text = "长按B确认"
        self.trend.visible = False
        self.address.bg = ui.ACCENT
        self.address.invalidate()
        self.adjust(0)

    CHARS = "0123456789.- ABCDEFGHIJKLMNOPQRSTUVWXYZ"

    def show_draft(self):
        self.field.text = "%s   文本编辑   %d/256" % (self.table.address, len(self.draft))
        # Show the insertion point even when the original value is wider than the LCD.
        tail = self.draft if len(self.draft) <= 12 else "..." + self.draft[-10:]
        self.preview.text = tail + "|"

    def cycle(self):
        self.cursor = (self.cursor + 1) % len(self.CHARS)
        self.character.text = self.CHARS[self.cursor].replace(" ", "_")

    def append(self):
        if len(self.draft) < 256:
            self.draft += self.CHARS[self.cursor]
            self.show_draft()

    def erase(self):
        self.draft = self.draft[:-1]
        self.show_draft()

    def commit(self):
        self.table.value = self.draft
        self.show_sheet()

    def adjust(self, delta):
        self.number = min(99999999, max(-9999999, self.number + delta))
        self.heading.text = str(self.number)

    def finish(self):
        if self.editing:
            if self.number != int(self.table.value):
                self.table.value = self.number
            self.show_sheet()
        else:
            self.show_menu()

    def _settings(self):
        page = self.settings = ui.Page()
        page.add(ui.Label(12, 4, 210, 30, "显示设置", ui.MINT))
        page.add(ui.Label(214, 4, 98, 30, "长按B菜单", ui.MUTED))
        self.focus = 0
        self.markers = []
        for i, caption in enumerate(("行趋势图", "按住 A 连发", "选中颜色")):
            y = 42 + 38 * i
            marker = page.add(ui.Icon(12, y + 4, "play", 16, ui.ACCENT))
            marker.visible = i == 0
            self.markers.append(marker)
            page.add(ui.Label(40, y, 178, 25, caption))
        self.graph = page.add(ui.Switch(258, 42, True))
        self.auto = page.add(ui.CheckBox(268, 80, True))
        self.palette = page.add(ui.RadioGroup(36, 151, 270, 28, ("薄荷", "蜜桃", "丁香")))
        footer(page, left("下一项", self.focus_next), right("更改", self.change, self.show_menu))

    def focus_next(self):
        self.markers[self.focus].visible = False
        self.focus = (self.focus + 1) % len(self.markers)
        self.markers[self.focus].visible = True

    def change(self):
        if self.focus == 2:
            self.palette.move(1)
        else:
            (self.graph if self.focus == 0 else self.auto).toggle()

    def _timer(self):
        page = self.timer = ui.Page()
        page.add(ui.Icon(12, 10, "clock", 20, ui.MINT))
        page.add(ui.Label(42, 4, 150, 30, "专注计时"))
        page.add(ui.Label(214, 4, 98, 30, "长按B菜单", ui.MUTED))
        self.clock = page.add(Digits(14, 54, 292, 62))
        self.bar = page.add(ui.ProgressBar(18, 130, 284, 8))
        self.duration = page.add(ui.Slider(18, 155, 204, 21, 25, 5, 60))
        self.minutes = page.add(ui.Label(230, 151, 82, 28, "25 分钟", ui.ACCENT))
        self.duration_key = left("加5分钟", self.set_time, self.set_time, self.set_time)
        self.start_key = right("开始", self.toggle, self.show_menu)
        footer(page, self.duration_key, self.start_key)
        self.running = False
        self.remaining = 25 * 60000
        self.update_clock()

    def set_time(self):
        if self.remaining == self.duration.value * 60000:
            if self.duration.value == 60:
                self.duration.value = 5
            else:
                self.duration.adjust(1)
        self.running = False
        self.remaining = self.duration.value * 60000
        self.minutes.text = "%d 分钟" % self.duration.value
        self.start_key.text, self.duration_key.text = "开始", "加5分钟"
        self.update_clock()

    def toggle(self):
        if self.remaining == 0:
            self.remaining = self.duration.value * 60000
        self.running = not self.running
        self.tick = time.ticks_ms()
        self.duration_key.text = "重置"
        self.start_key.text = "暂停" if self.running else "继续"

    def update_clock(self):
        if self.running:
            now = time.ticks_ms()
            self.remaining = max(0, self.remaining - time.ticks_diff(now, self.tick))
            self.tick = now
            if self.remaining == 0:
                self.running = False
                self.start_key.text = "再来"
        self.bar.value = 100 - self.remaining * 100 // (self.duration.value * 60000)
        self.clock.seconds = (self.remaining + 999) // 1000


class Digits(ui.Widget):
    """A custom seven-segment widget, redrawn only on a second boundary."""
    _seconds = None

    @property
    def seconds(self):
        return self._seconds

    @seconds.setter
    def seconds(self, value):
        if self._seconds != value:
            self._seconds = value
            self.invalidate()

    def draw(self, screen):
        digits = "%02d%02d" % (self.seconds // 60, self.seconds % 60)
        for i, digit in enumerate(digits):
            x = self.x + (24, 84, 164, 224)[i]
            mask = (63, 6, 91, 79, 102, 109, 125, 7, 127, 111)[int(digit)]
            for bit, (dx, dy, w, h) in enumerate(((5, 0, 34, 7), (37, 5, 7, 24),
                    (37, 33, 7, 24), (5, 55, 34, 7), (0, 33, 7, 24), (0, 5, 7, 24), (5, 28, 34, 7))):
                ui.box(screen.frame, x + dx, self.y + dy, w, h, ui.INK if mask & (1 << bit) else ui.PANEL, 3)
        for dy in (18, 43):
            screen.frame.draw_circle(self.x + 146, self.y + dy, 4, color=ui.ACCENT, fill=True)


def main():
    with ui.Screen(keys=ui.Keys(button_a, button_b)) as screen:
        demo = Demo(screen)
        while True:
            demo.update_clock()
            screen.update()
            time.sleep_ms(12)


if __name__ == "__main__":
    main()
