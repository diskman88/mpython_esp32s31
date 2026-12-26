# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0

"""编码电机驱动 · 接线实验。传入已核实地址的共享 I²C 总线。不要释放公共总线。电机接驱动板，主控只连接 I²C。速度 −100 至 100。确认轮子悬空和供电后才能启动，退出时 stop()。"""

from encoder_motor import EncoderMotor


def run(bus):
    motor = EncoderMotor(bus)
    motor.stop()
