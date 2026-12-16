# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Monochrome drawing API backed by the board's shared RGB565 display."""
import mpython


class OLED:
    def fill(self, type=0):
        mpython.screen.fill(0xffff if type else 0)

    def show(self):
        mpython.screen.show()

    def DispChar(self, text, x=10, y=10, type=1, wrap=False):
        mpython.screen.DispChar(str(text), x, y, 0xffff if type else 0, wrap)

    def deinit(self):
        mpython.screen_deinit()


oled = OLED()
