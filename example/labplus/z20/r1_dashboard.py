# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Z20 + LabPlus R1. Use 3.3 V Echo on P13. Press B to exit."""
import time
import display
import image
from mpython import button_b
from r1_remote import Remote, key_code
from labplus_R1 import Robot

BG, PANEL, TRACK = 0x0843, 0x10C6, 0x21EB
WHITE, MUTED, CYAN, GREEN, GOLD = 0xFFFF, 0x9D56, 0x26DF, 0x3F70, 0xFDC6


def box(img, x, y, w, h, color):
    img.draw_rectangle(x, y, w, h, color=color, fill=True)


def text(img, x, y, label, color=WHITE):
    # The Z20 font baseline is 27 px below the line origin.
    img.draw_string_utf8(x, y - 9, label, color=color)


def paint(img, lines, bits, light, distance, key, count):
    box(img, 0, 0, 320, 240, BG)
    text(img, 9, 3, "R1 传感器", CYAN)
    text(img, 146, 3, "在线" if lines else "重连中", GREEN if lines else GOLD)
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


def main():
    remote = None
    lcd = display.Display()
    car = None
    key = lines = light = distance = None
    bits = count = 0
    armed = False
    try:
        remote = Remote()
        img = image.Image(320, 240, image.RGB565)
        now = time.ticks_ms()
        sensors_due = sonar_due = screen_due = now
        while True:
            if not button_b.is_pressed():
                armed = True
            elif armed:
                break

            # Service input first. A fresh key bypasses the normal display period.
            key_event = remote.read()
            now = time.ticks_ms()
            if key_event is not None:
                key = key_event
                count += 1
                screen_due = now

            # Run at most one blocking operation before checking the remote again.
            if time.ticks_diff(now, screen_due) >= 0:
                paint(img, lines, bits, light, distance, key, count)
                lcd.write(img, fit=False)
                screen_due = time.ticks_add(time.ticks_ms(), 125)
            elif time.ticks_diff(now, sensors_due) >= 0:
                try:
                    if car is None:
                        car = Robot()
                        car.line_led(True)
                        sensors_due = time.ticks_add(now, 20)
                    else:
                        lines = car.line()
                        bits = car.line_dig()
                        light = car.light()
                        sensors_due = time.ticks_add(now, 100)
                except OSError:
                    if car is not None:
                        try:
                            car.line_led(False)
                        except OSError:
                            pass
                    car = lines = light = distance = None
                    bits = 0
                    sensors_due = time.ticks_add(now, 500)
            elif car is not None and time.ticks_diff(now, sonar_due) >= 0:
                try:
                    distance = car.distance_cm()
                except OSError:
                    distance = None
                sonar_due = time.ticks_add(now, 250)
            else:
                time.sleep_ms(3)
    finally:
        try:
            if car is not None:
                car.line_led(False)
        finally:
            try:
                if remote is not None:
                    remote.deinit()
            finally:
                lcd.deinit()


main()
