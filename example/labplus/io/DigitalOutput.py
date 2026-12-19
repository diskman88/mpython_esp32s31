# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

from labplus_io import DigitalOutput


def idle(pin, active_level):
    # 仅在核实模块有效电平后调用，保持关闭。
    with DigitalOutput(pin, active_level=active_level) as output:
        output.off()
