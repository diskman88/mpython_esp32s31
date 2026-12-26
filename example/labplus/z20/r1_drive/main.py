# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Z20 + R1。开机停车，1 循迹，2/OK 停车，方向键手动，3～7 灯效，0 关灯。
请架空车轮初测。PID 松键后仍会行驶。P13 回波需 3.3 V。按 B 停车退出。
"""
import time
import display
import image
from mpython import button_b
from r1_remote import Remote, key_code
from labplus_R1 import Robot

BG, PANEL, TRACK = 0x0843, 0x10C6, 0x21EB
WHITE, MUTED, CYAN, GREEN, GOLD = 0xFFFF, 0x9D56, 0x26DF, 0x3F70, 0xFDC6


SPEED = 80        # 手动前进、后退速度（%）
TURN = 45         # 原地转向速度（%）
PID_SPEED = 80    # 从控 PID 基础速度（%）
TIMEOUT_MS = 250  # 手动控制未收到续帧时停车

# 左轮、右轮。正数前进，负数后退。
WHEELS = {
    "UP": (SPEED, SPEED),
    "DOWN": (-SPEED, -SPEED),
    "LEFT": (-TURN, TURN),
    "RIGHT": (TURN, -TURN),
}

# 前灯效果编号、步进间隔（单位 10 ms）
LIGHTS = {
    "3": (1, 25),  # 红蓝同步闪
    "4": (2, 25),  # 红蓝交替闪
    "5": (3, 20),  # 七色同步循环
    "6": (4, 20),  # 七色错开循环
    "7": (5, 10),  # 红蓝爆闪
}


def box(img, x, y, w, h, color):
    img.draw_rectangle(x, y, w, h, color=color, fill=True)


def text(img, x, y, label, color=WHITE):
    # The Z20 font baseline is 27 px below the line origin.
    img.draw_string_utf8(x, y - 9, label, color=color)


def paint(img, lines, bits, light, distance, key, count, mode):
    box(img, 0, 0, 320, 240, BG)
    text(img, 9, 3, "R1 传感器", CYAN)
    state = {"STOP": "手动 停车", "PID": "PID 循迹", "UP": "手动 前进",
             "DOWN": "手动 后退", "LEFT": "手动 左转", "RIGHT": "手动 右转"}
    text(img, 130, 3, state.get(mode, "重连中"), GREEN if mode else GOLD)
    text(img, 246, 3, "B 退出", MUTED)
    box(img, 6, 29, 308, 106, PANEL)
    text(img, 14, 32, "循迹", WHITE)
    text(img, 186, 32, "亮点表示压线", MUTED)
    for i in range(5):
        x = 10 + 60 * i
        hit = bits & (1 << i)
        color = GREEN if hit else CYAN
        box(img, x + 10, 57, 40, 33, TRACK)
        if lines:
            h = min(33, lines[i] * 33 // 4095)
            if h:
                box(img, x + 10, 90 - h, 40, h, color)
        text(img, x + 8, 92, "%4d" % lines[i] if lines else " --", color)
        img.draw_circle(x + 30, 123, 5, color=GREEN if hit else TRACK, fill=True)
    for i in range(2):
        x = 6 + 156 * i
        box(img, x, 140, 152, 38, PANEL)
        text(img, x + 8, 148, ("左光敏", "右光敏")[i], MUTED)
        text(img, x + 88, 148, "%4d" % light[i] if light else "--", GOLD)
        box(img, x, 183, 152, 52, PANEL)
    text(img, 14, 185, "超声波", MUTED)
    text(img, 170, 185, "红外 #%d" % count, MUTED)
    text(img, 14, 208, "%.1f cm" % distance if distance is not None else "--", CYAN)
    text(img, 170, 208, "%s 0x%02X" % (key, key_code(key)) if key is not None else "--", GREEN)


class Drive:
    def __init__(self, car):
        self.car = car
        self.mode = "STOP"
        self.last_signal = 0
        self.light = None
        car.stop()
        car.line_led(True)  # 手动模式也显示循迹数据

    def update(self, key, now):
        if key in ("2", "OK"):
            self.car.pid_stop()  # 同时退出 PID 并停止双轮
            self.mode = "STOP"
        elif key == "1" and self.mode != "PID":
            self.car.pid_start(base=PID_SPEED)
            self.mode = "PID"
        elif key in WHEELS and self.mode != "PID":
            if key != self.mode:
                self.car.drive(*WHEELS[key])
                self.mode = key
            self.last_signal = now
        elif key in LIGHTS and key != self.light:
            effect, interval = LIGHTS[key]
            if effect in (1, 2):
                self.car.rgb(1, 4)
            self.car.rgb_effect(effect, interval)
            self.light = key
        elif key == "0" and self.light != "0":
            self.car.rgb(0, 0)
            self.light = "0"

        if self.mode in WHEELS and time.ticks_diff(now, self.last_signal) >= TIMEOUT_MS:
            self.car.stop()
            self.mode = "STOP"


def main():
    lcd = display.Display()
    car = drive = remote = None
    key = lines = light = distance = None
    bits = count = 0
    armed = False
    try:
        img = image.Image(320, 240, image.RGB565)
        now = time.ticks_ms()
        sensors_due = sonar_due = screen_due = now
        while True:
            if not button_b.is_pressed():
                armed = True
            elif armed:
                break

            now = time.ticks_ms()
            try:
                if drive is None and time.ticks_diff(now, sensors_due) >= 0:
                    car = Robot()
                    drive = Drive(car)
                    sensors_due = time.ticks_add(now, 20)
                    # 连接成功并停车后再开始收码，不重放断线时的指令。
                    remote = Remote()

                if drive is not None:
                    event = remote.read(repeat=True)
                    mode = drive.mode
                    drive.update(event, now)
                    if event is not None:
                        key = event
                        count += 1  # 计入长按续帧
                    if event is not None or drive.mode != mode:
                        screen_due = now

                if time.ticks_diff(now, screen_due) >= 0:
                    mode = drive.mode if drive is not None else None
                    paint(img, lines, bits, light, distance, key, count, mode)
                    lcd.write(img, fit=False)
                    screen_due = time.ticks_add(time.ticks_ms(), 125)
                elif drive is not None and time.ticks_diff(now, sensors_due) >= 0:
                    lines = car.line()
                    bits = car.line_dig()
                    light = car.light()
                    sensors_due = time.ticks_add(now, 100)
                elif drive is not None and time.ticks_diff(now, sonar_due) >= 0:
                    try:
                        distance = car.distance_cm()
                    except OSError:
                        distance = None
                    sonar_due = time.ticks_add(now, 250)
                else:
                    time.sleep_ms(5)
            except OSError:
                if car is not None:
                    try:
                        car.stop()
                    except OSError:
                        pass
                if remote is not None:
                    remote.deinit()
                car = drive = remote = None
                key = lines = light = distance = None
                bits = 0
                sensors_due = time.ticks_add(now, 500)
                screen_due = now
    finally:
        try:
            if car is not None:
                car.stop()
                car.line_led(False)
        finally:
            try:
                if remote is not None:
                    remote.deinit()
            finally:
                lcd.deinit()


main()
