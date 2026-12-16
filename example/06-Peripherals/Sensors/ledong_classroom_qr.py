# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import time
import educore
import gui
import mpython

try:
    lux = educore.light().read()
    hpa = educore.pressure().read()
    text = "%.1f lx / %.1f hPa" % (lux, hpa)
    print(text)
    screen = mpython.screen
    screen.clear(0)
    screen.DispChar(text, 4, 4)
    gui.UI().qr_code(text, 4, 36, 4)
    screen.show()
    time.sleep(5)
finally:
    mpython.deinit()
