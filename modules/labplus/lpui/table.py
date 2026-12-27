# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""Editable tables and bounded CSV import and export."""
from .core import BG, INK, MINT, MUTED, PANEL, Widget, _add_region, _MAX_REGIONS, box


class Table(Widget):
    """Editable grid of literal strings with a scrolling viewport and fixed headers."""

    def __init__(self, x, y, w, h, rows, cell_width=60, row_height=26, color=MINT):
        super().__init__(x, y, w, h)
        if cell_width < 24 or row_height < 18 or w < 40 + cell_width or h < row_height * 2:
            raise ValueError("table needs space for headers and a cell")
        self.cell_width, self.row_height, self.color = cell_width, row_height, color
        self._cols = (w - 40) // cell_width
        self._lines = h // row_height - 1
        self._replace([[str(v) for v in row] for row in rows])

    def _replace(self, rows):
        if not rows or not rows[0]:
            raise ValueError("empty table")
        n, m = len(rows), len(rows[0])
        if n > 256 or m > 26 or n * m > 4096:
            raise ValueError("table too large")
        for row in rows:
            if len(row) != m or any(len(v) > 256 for v in row):
                raise ValueError("expected rectangular data and cells up to 256 characters")
        self._rows = rows
        self.shape = (n, m)
        self.row = self.column = self._top = self._left = 0
        self.invalidate()

    def load_csv(self, stream):
        """Replace the sheet only after a complete, successful parse."""
        self._replace(_read_csv(stream))

    def write_csv(self, stream):
        _write_csv(stream, self._rows)

    def _check(self, row, column):
        if (type(row) is not int or type(column) is not int or
                not (0 <= row < self.shape[0] and 0 <= column < self.shape[1])):
            raise IndexError("cell outside table")

    def get_cell(self, row, column):
        self._check(row, column)
        return self._rows[row][column]

    def _mark(self, i, j):
        # Between clean (False) and fully dirty (True), retain a bounded list
        # of viewport cells. Index -1 identifies a fixed row or column header.
        if self._dirty is True or not self.visible:
            return
        if not self._dirty:
            self._dirty = []
        cell = (i, j)
        if cell not in self._dirty:
            if len(self._dirty) == _MAX_REGIONS:
                self.invalidate()
            else:
                self._dirty.append(cell)

    def set_cell(self, row, column, value):
        self._check(row, column)
        value = str(value)
        if len(value) > 256:
            raise ValueError("cell too long")
        if self._rows[row][column] != value:
            self._rows[row][column] = value
            i, j = row - self._top, column - self._left
            if 0 <= i < self._lines and 0 <= j < self._cols:
                self._mark(i, j)

    @property
    def address(self):
        return chr(65 + self.column) + str(self.row + 1)

    @property
    def value(self):
        return self.get_cell(self.row, self.column)

    @value.setter
    def value(self, value):
        self.set_cell(self.row, self.column, value)

    def select(self, row, column):
        self._check(row, column)
        if row == self.row and column == self.column:
            return
        i, j = row - self._top, column - self._left
        if 0 <= i < self._lines and 0 <= j < self._cols:
            old_i, old_j = self.row - self._top, self.column - self._left
            self._mark(old_i, old_j)
            self._mark(i, j)
            if old_i != i:
                self._mark(old_i, -1)
                self._mark(i, -1)
            if old_j != j:
                self._mark(-1, old_j)
                self._mark(-1, j)
        else:
            self._top = min(row, max(self._top, row - self._lines + 1))
            self._left = min(column, max(self._left, column - self._cols + 1))
            self.invalidate()
        self.row, self.column = row, column

    def move(self, rows=0, columns=0):
        self.select((self.row + rows) % self.shape[0], (self.column + columns) % self.shape[1])

    def _draw_cell(self, screen, i, j, cols, regions):
        row, col = self._top + i, self._left + j
        rh, width = self.row_height, self.w - 40
        y = self.y + (i + 1) * rh
        x = self.x + (40 + j * width // cols if j >= 0 else 0)
        w = self.x + 40 + (j + 1) * width // cols - x
        if i == -1 or j == -1:
            box(screen.frame, x, y, w, rh, PANEL)
            label = chr(65 + col) if i == -1 else str(row + 1)
            active = col == self.column if i == -1 else row == self.row
            fg = self.color if active else MUTED
        else:
            active = row == self.row and col == self.column
            box(screen.frame, x, y, w - 1, rh - 1, self.color if active else screen.page.bg)
            label = self._rows[row][col]
            fg = BG if active else INK
        screen.text(x + 2, y, w - 4, rh - 1, label, fg, "center")
        if regions is not None:
            _add_region(regions, x, y, w, rh)

    def _draw_changes(self, screen, regions):
        if self._dirty is True:
            super()._draw_changes(screen, regions)
            return
        cols = min(self.shape[1], self._cols)
        for i, j in self._dirty:
            self._draw_cell(screen, i, j, cols, regions)

    def draw(self, screen):
        n, m = self.shape
        cols, lines = min(m, self._cols), min(n, self._lines)
        box(screen.frame, self.x, self.y, self.w, (lines + 1) * self.row_height, PANEL)
        for i in range(-1, lines):
            for j in range(-1, cols):
                if i != -1 or j != -1:
                    self._draw_cell(screen, i, j, cols, None)


def _read_csv(stream):
    """Read a bounded UTF-8 CSV from a blocking text stream."""
    rows, row, field = [], [], []
    width = total = 0
    quoted = closed = after_cr = False
    first = True
    while True:
        chunk = stream.read(256)
        if not isinstance(chunk, str):
            raise ValueError("CSV requires a text stream")
        if not chunk:
            if quoted:
                raise ValueError("unterminated CSV quote")
            if not (row or field or closed):
                break
            chunk = "\n"  # Commit the last record without a line ending.
        else:
            if first and chunk.startswith("\ufeff"):
                chunk = chunk[1:]
            first = False
            total += len(chunk)
            if total > 65535:
                raise ValueError("CSV exceeds 65535 characters")
        for ch in chunk:
            if after_cr:
                after_cr = False
                if ch == "\n":
                    continue
            if quoted:
                if ch == '"':
                    quoted, closed = False, True
                    continue
            elif ch == '"':
                if not closed:
                    if field:
                        raise ValueError("quote inside unquoted CSV field")
                    quoted = True
                    continue
                quoted, closed = True, False  # Doubled quote.
            elif ch in ",\r\n":
                closed = False
                row.append("".join(field))
                field = []
                if len(row) > 26:
                    raise ValueError("CSV exceeds 26 columns")
                if ch != ",":
                    after_cr = ch == "\r"
                    width = max(width, len(row))
                    rows.append(row)
                    row = []
                    if len(rows) > 256 or len(rows) * width > 4096:
                        raise ValueError("CSV exceeds 256 rows or 4096 cells")
                continue
            elif closed:
                raise ValueError("unexpected text after CSV quote")
            if len(field) >= 256:
                raise ValueError("CSV field exceeds 256 characters")
            field.append(ch)
    if not rows:
        raise ValueError("empty CSV")
    for row in rows:
        row.extend([""] * (width - len(row)))
    return rows


def _write_csv(stream, rows):
    """Write UTF-8 with a BOM and CRLF record endings for Excel."""
    stream.write("\ufeff")
    for row in rows:
        fields = []
        for value in row:
            s = str(value)
            if not s or "," in s or '"' in s or "\r" in s or "\n" in s:
                s = '"' + s.replace('"', '""') + '"'
            fields.append(s)
        stream.write(",".join(fields) + "\r\n")
