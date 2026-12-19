# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

from labplus_io import PWMOutput


def idle(pin, freq):
    # 仅用于高电平有效且已核实 PWM 频率的模块。
    with PWMOutput(pin, freq=freq) as output:
        output.write(0)
