# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Device Core sends the shared imports and one probe at a time."""
import time
import mpython as board


def bus():
    addresses = board.i2c.scan()
    missing = [a for a in (0x11, 0x2f, 0x30, 0x53, 0x55, 0x6b, 0x76) if a not in addresses]
    if missing:
        raise ValueError("missing I2C: " + str([hex(a) for a in missing]))
    return [hex(a) for a in addresses]


def memory():
    import gc
    gc.collect()
    free = gc.mem_free()
    buf = bytearray(1024 * 1024)
    for pattern in (0x55, 0xaa):
        for i in range(0, len(buf), 1024):
            buf[i] = (i // 1024 ^ pattern) & 255
        for i in range(0, len(buf), 1024):
            if buf[i] != ((i // 1024 ^ pattern) & 255):
                raise ValueError("heap mismatch at %d" % i)
    return dict(free=free, sampled=len(buf) // 1024)


def motion():
    x, y, z, gx, gy, gz, temp = board.imu.read()
    g = (x*x + y*y + z*z)**0.5 / 9.807
    if not 0.75 <= g <= 1.25 or not all(abs(v) < 30 for v in (gx, gy, gz)):
        raise ValueError("stationary IMU: " + str((g, gx, gy, gz)))
    return dict(g=g, dps=[gx, gy, gz], celsius=temp)


def pressure():
    temp, pa = board.barometer.read()
    if not (30000 <= pa <= 110000 and -40 <= temp <= 85):
        raise ValueError("barometer: " + str((temp, pa)))
    return dict(celsius=temp, Pa=pa)


def magnetic():
    m = board.magnetic
    xyz = [m.get_x(), m.get_y(), m.get_z()]
    if not any(xyz) or not all(abs(v) < 30000 for v in xyz):
        raise ValueError("magnetic field: " + str(xyz))
    return dict(mG=xyz)


def light():
    lux = board.light.read()
    if not 0 <= lux < 1000000:
        raise ValueError("invalid light level")
    return dict(lux=lux)


def battery():
    mv = board.battery.voltage()
    if not 0 < mv < 65535:
        raise ValueError("battery mV: " + str(mv))
    return dict(mV=mv)


def reader():
    board.rfid.init()
    time.sleep_ms(200)
    return dict(card_present=board.rfid.uid() is not None)


def card():
    for _ in range(80):
        if board.rfid.uid():
            return True
        time.sleep_ms(100)
    raise ValueError("no card")


def button():
    for level in (0, 1, 0):
        for _ in range(200):
            if board.button_a.status() == level:
                time.sleep_ms(30)
                if board.button_a.status() == level:
                    break
            time.sleep_ms(20)
        else:
            raise ValueError("button A timeout")
    return True


def shade():
    values = []
    for _ in range(35):
        values.append(board.light.read())
        time.sleep_ms(150)
    if max(values) - min(values) < 5:
        raise ValueError("light change below 5 lx")
    return dict(min_lux=min(values), max_lux=max(values))


def lcd():
    s = board.screen
    if (s.lcd_width, s.lcd_height) != (480, 854):
        raise ValueError("LCD dimensions")
    for color in (0xf800, 0x07e0, 0x001f, 0xffff, 0):
        s.fill(color)
        s.show()
        time.sleep_ms(800)
    return [480, 854]


def touch():
    import lcd_touch
    s = board.screen
    tp = lcd_touch.Touch()
    try:
        w, h = s.lcd_width, s.lcd_height
        for x, y in ((50, 50), (w-50, 50), (w-50, h-50), (50, h-50), (w//2, h//2)):
            s.fill(0)
            s.fill_rect(x-30, y-30, 60, 60, 0xffff)
            s.show()
            for _ in range(200):
                if any(abs(a-x) <= 35 and abs(b-y) <= 35 for a, b in tp.read()):
                    break
                time.sleep_ms(25)
            else:
                raise ValueError("touch timeout at " + str((x, y)))
        return 5
    finally:
        tp.deinit()


def camera():
    import sensor
    sensor.reset()
    try:
        sensor.set_pixformat(sensor.RGB565)
        sensor.set_framesize(sensor.QVGA)
        lcd = board.screen()
        for _ in range(12):
            frame = sensor.snapshot()
            if (frame.width(), frame.height()) != (320, 240):
                raise ValueError("unexpected frame size")
            lcd.write(frame)
            time.sleep_ms(180)
        return dict(sensor_id=hex(sensor.get_id()), frames=12)
    finally:
        sensor.shutdown()


def microphone():
    import audio
    audio.recorder_init()
    try:
        values = []
        for _ in range(30):
            values.append(audio.loudness())
            time.sleep_ms(80)
        if min(values) == max(values):
            raise ValueError("constant microphone level")
        return dict(low=min(values), high=max(values))
    finally:
        audio.recorder_deinit()


def speaker():
    import audio
    import math
    import struct
    wave = bytearray(3200)
    for i in range(800):
        v = int(5000 * math.sin(2 * math.pi * i / 20))
        struct.pack_into("<hh", wave, i * 4, v, v)
    audio.init("play")
    try:
        audio.volume(30)
        for _ in range(16):
            if audio.write(wave) != len(wave):
                raise OSError("short PCM write")
        return dict(Hz=800)
    finally:
        audio.deinit()


def loopback():
    from machine import Pin
    pairs = {0: 1, 1: 0, 2: 3, 3: 2, 4: 6, 6: 4}
    pins = {}
    errors = []
    try:
        for n in pairs:
            pins[n] = Pin(board.pins_remap_esp32[n], Pin.IN, Pin.PULL_DOWN)
        for n, partner in pairs.items():
            try:
                pins[n].init(Pin.OUT, pull=None, value=0)
                for level in (1, 0):
                    pins[partner].init(Pin.IN, Pin.PULL_DOWN if level else Pin.PULL_UP)
                    pins[n].value(level)
                    time.sleep_ms(5)
                    for k in pins:
                        if k != n and pins[k].value() != (level if k == partner else 0):
                            errors.append([n, level, k])
            finally:
                pins[n].init(Pin.IN, Pin.PULL_DOWN)
                pins[partner].init(Pin.IN, Pin.PULL_DOWN)
    finally:
        for pin in pins.values():
            pin.init(Pin.IN, pull=None)
    if errors:
        raise ValueError("drive,level,unexpected: " + str(errors))
    return dict(directions=6)


def motor(channel):
    if channel not in (1, 2):
        raise ValueError("motor channel")
    for speed in (40, -40):
        try:
            board.motor.set_speed(channel, speed)
            time.sleep_ms(600)
        finally:
            board.motor.set_speed(channel, 0)
        time.sleep_ms(800)
    return channel


def wifi():
    import network
    sta = network.WLAN(network.STA_IF)
    active = sta.active()
    try:
        sta.active(True)
        count = len(sta.scan())
        if not count:
            raise ValueError("no visible AP")
        return dict(visible=count)
    finally:
        if not active:
            sta.active(False)
