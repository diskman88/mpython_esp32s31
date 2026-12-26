# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""Labplus 力传感器 · 接线实验。确认 0x50，返回牛顿和克。"""

from forece import Forece


def run(bus):
    return Forece(bus).read()
