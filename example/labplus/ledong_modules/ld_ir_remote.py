# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""红外遥控接收 · 接线实验。输入本板解析后的 GPIO 编号。"""

from ir_remote import IRReceiver


def run(gpio):
    receiver = IRReceiver(gpio)
    try:
        return receiver.scan()
    finally:
        receiver.deinit()
