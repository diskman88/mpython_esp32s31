# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import time
from audio import sr

sr.init(wakeup_word='我在', timeout=6000)
sr.add(1, 'kai deng')
sr.add(2, 'guan deng')
sr.update()
try:
    while True:
        command = sr.get_latest_id()
        if command:
            print('Command:', command)
        time.sleep_ms(100)
finally:
    sr.deinit()
