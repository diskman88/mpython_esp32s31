# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""Lightweight UI for RGB565 displays. Import media and game components separately."""
from .core import ACCENT, BG, INK, MINT, MUTED, PANEL, Keys, Layer, Page, Screen, Widget, box
from .widgets import Badge, Button, Card, CheckBox, Icon, Label, Menu, ProgressBar, RadioGroup, Slider, Switch


def __getattr__(name):
    # Keep the public widget names while loading heavier components on demand.
    global Table, Sparkline, Canvas, ImageView, CameraView, GameView, Sprite, TileMap, Collision, Timer, Animation
    if name == "Table":
        from .table import Table
    elif name == "Sparkline":
        from .chart import Sparkline
    elif name in ("Canvas", "ImageView"):
        from .graphics import Canvas, ImageView
    elif name == "CameraView":
        from .camera import CameraView
    elif name in ("GameView", "Sprite", "TileMap", "Collision"):
        from .game import GameView, Sprite, TileMap, Collision
    elif name in ("Timer", "Animation"):
        from .animation import Timer, Animation
    else:
        raise AttributeError(name)
    return globals()[name]
