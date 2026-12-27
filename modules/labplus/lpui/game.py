# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0
"""Clipped sprites and tiled backgrounds drawn directly into the LPUI frame."""

from .core import BG, _RegionWidget, _native_blit, box


def _size(image):
    w, h = image.width(), image.height()
    if w < 1 or h < 1:
        raise ValueError("empty image")
    return w, h


class Sprite:
    """Local integer coordinates. Swap image for animation or invalidate after drawing in place.

    Images are borrowed. Optional 256-pixel GRAYSCALE alpha and RGB565 color
    palettes are passed to draw_image, e.g. for indexed transparent sprites.
    """

    def __init__(self, x, y, image, *, alpha=255, alpha_palette=None, color_palette=None, visible=True):
        self._view = None
        self._image = image
        self.w, self.h = _size(image)
        self._visible = bool(visible)
        self._alpha_palette, self._color_palette = alpha_palette, color_palette
        self._alpha = 255
        self.alpha = alpha
        self._x = self._y = 0
        self.move_to(x, y)

    def invalidate(self):
        if self._view is not None and self._visible and self._alpha:
            self._view._mark(self._x, self._y, self.w, self.h)

    def move_to(self, x, y):
        """Move the top left corner. Negative coordinates are allowed."""
        if type(x) is not int or type(y) is not int:
            raise ValueError("expected integer coordinates")
        if x != self._x or y != self._y:
            self.invalidate()
            self._x, self._y = x, y
            self.invalidate()

    @property
    def x(self):
        return self._x

    @x.setter
    def x(self, x):
        self.move_to(x, self._y)

    @property
    def y(self):
        return self._y

    @y.setter
    def y(self, y):
        self.move_to(self._x, y)

    @property
    def image(self):
        return self._image

    @image.setter
    def image(self, image):
        if image is not self._image:
            w, h = _size(image)
            if w != self.w or h != self.h:
                self.invalidate()
            self._image, self.w, self.h = image, w, h
            self.invalidate()

    @property
    def visible(self):
        return self._visible

    @visible.setter
    def visible(self, value):
        if bool(value) != self._visible:
            if self._view is not None and self._alpha:
                self._view._mark(self._x, self._y, self.w, self.h)
            self._visible = bool(value)

    @property
    def alpha(self):
        return self._alpha

    @alpha.setter
    def alpha(self, value):
        if type(value) is not int or not 0 <= value <= 255:
            raise ValueError("alpha must be an integer from 0 to 255")
        if value != self._alpha:
            if self._view is not None and self._visible:
                self._view._mark(self._x, self._y, self.w, self.h)
            self._alpha = value

    @property
    def alpha_palette(self):
        return self._alpha_palette

    @alpha_palette.setter
    def alpha_palette(self, palette):
        if palette is not self._alpha_palette:
            self._alpha_palette = palette
            self.invalidate()

    @property
    def color_palette(self):
        return self._color_palette

    @color_palette.setter
    def color_palette(self, palette):
        if palette is not self._color_palette:
            self._color_palette = palette
            self.invalidate()


class TileMap:
    """A rectangular grid of zero-based indices into up to 256 equal-sized images."""

    def __init__(self, images, rows):
        self._images = tuple(images)
        if not 1 <= len(self._images) <= 256:
            raise ValueError("expected 1 to 256 tile images")
        self.tile_width, self.tile_height = size = _size(self._images[0])
        for image in self._images:
            if _size(image) != size:
                raise ValueError("tile sizes must match")
        self._rows = [bytearray(row) for row in rows]
        if not self._rows or not self._rows[0]:
            raise ValueError("empty tile map")
        for row in self._rows:
            if len(row) != len(self._rows[0]) or max(row) >= len(self._images):
                raise ValueError("expected a rectangular grid of valid tile indices")
        self._view = None

    def get(self, row, column):
        """Read a tile index. Both coordinates are zero-based."""
        if row < 0 or column < 0:
            raise IndexError("tile outside map")
        return self._rows[row][column]

    def set(self, row, column, index):
        """Replace a single background tile and repaint any sprites above it."""
        if type(index) is not int or not 0 <= index < len(self._images):
            raise ValueError("unknown tile index")
        if self.get(row, column) != index:
            self._rows[row][column] = index
            if self._view is not None:
                w, h = self.tile_width, self.tile_height
                self._view._mark(column * w, row * h, w, h)


class GameView(_RegionWidget):
    """Fixed viewport. Draw the background, then tiles, then sprites in insertion order."""

    def __init__(self, x, y, w, h, bg=BG, *, tiles=None):
        super().__init__(x, y, w, h)
        self.bg = bg
        self._sprites = []
        self._tiles = None
        self.tiles = tiles

    @property
    def tiles(self):
        return self._tiles

    @tiles.setter
    def tiles(self, tiles):
        if tiles is self._tiles:
            return
        if tiles is not None:
            if not isinstance(tiles, TileMap) or tiles._view is not None:
                raise ValueError("expected an unattached TileMap")
            tiles._view = self
        if self._tiles is not None:
            self._tiles._view = None
        self._tiles = tiles
        self.invalidate()

    def add(self, sprite):
        """Attach a sprite above existing layers and return it."""
        if not isinstance(sprite, Sprite) or sprite._view is not None:
            raise ValueError("expected an unattached Sprite")
        self._sprites.append(sprite)
        sprite._view = self
        sprite.invalidate()
        return sprite

    def remove(self, sprite):
        """Detach a sprite and restore the background under it."""
        self._sprites.remove(sprite)
        sprite.invalidate()
        sprite._view = None

    def draw_region(self, screen, roi):
        """Repaint a pre-clipped local (x, y, width, height) rectangle."""
        x, y, w, h = roi
        frame = screen.frame
        # Recompose each rectangle from the bottom to avoid stale pixels and
        # repeated alpha blending of unchanged sprites that intersect it.
        box(frame, self.x + x, self.y + y, w, h, self.bg)
        right, bottom = x + w, y + h
        tiles = self._tiles
        if tiles is not None:
            tw, th = tiles.tile_width, tiles.tile_height
            cols = min(len(tiles._rows[0]), (right + tw - 1) // tw)
            rows = min(len(tiles._rows), (bottom + th - 1) // th)
            for i in range(y // th, rows):
                row = tiles._rows[i]
                ty = i * th
                top = max(ty, y)
                height = min(ty + th, bottom) - top
                for j in range(x // tw, cols):
                    tx = j * tw
                    left = max(tx, x)
                    width = min(tx + tw, right) - left
                    tile = tiles._images[row[j]]
                    if width == tw and height == th:
                        frame.draw_image(tile, self.x + tx, self.y + ty)
                    else:
                        frame.draw_image(tile, self.x + left, self.y + top,
                                         roi=(left - tx, top - ty, width, height))
        for sprite in self._sprites:
            if not sprite._visible or not sprite._alpha:
                continue
            sx, sy = sprite._x, sprite._y
            left, top = max(sx, x), max(sy, y)
            width = min(sx + sprite.w, right) - left
            height = min(sy + sprite.h, bottom) - top
            if width > 0 and height > 0:
                crop = None
                if width != sprite.w or height != sprite.h:
                    crop = (left - sx, top - sy, width, height)
                if (_native_blit is not None and sprite._alpha_palette is None and sprite._color_palette is None
                        and _native_blit(frame, sprite._image, self.x + left, self.y + top, crop, sprite._alpha)):
                    continue
                frame.draw_image(sprite._image, self.x + left, self.y + top,
                                 roi=crop, alpha=sprite._alpha,
                                 alpha_palette=sprite._alpha_palette, color_palette=sprite._color_palette)


class Collision:
    """Geometry tests independent of sprite visibility, alpha and clipping."""

    @staticmethod
    def rect(a, b):
        """Return whether two sprite bounds overlap with positive area."""
        return (a.x < b.x + b.w and b.x < a.x + a.w
                and a.y < b.y + b.h and b.y < a.y + a.h)

    @staticmethod
    def circle(x1, y1, r1, x2, y2, r2):
        """Return whether two circles overlap or touch."""
        if r1 < 0 or r2 < 0:
            raise ValueError("negative radius")
        dx, dy = x2 - x1, y2 - y1
        return dx * dx + dy * dy <= (r1 + r2) * (r1 + r2)
