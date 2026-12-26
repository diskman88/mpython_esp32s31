# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""乐动颜色传感器 · 接线实验。传入已核实地址的共享 I²C 总线。不要释放公共总线。靠近物体并遮挡环境光。未就绪返回 None，成功返回 R、G、B 三个分量。"""

from ledong_color import Color


def run(bus):
    return Color(bus).read()
