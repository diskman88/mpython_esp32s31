# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""LabPlus R1 edge connector. CH582M protocol 0x14, 7-bit address 0x12."""

_active = None


def _check(value, maximum=255, minimum=0):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError("expected integer %d..%d" % (minimum, maximum))
    return value


def _wheel(speed):
    _check(speed, 100, -100)
    return (2 if speed < 0 else int(speed > 0), abs(speed))


def deinit():
    """Stop motion requested by this module before Z20 soft reset."""
    if _active is not None:
        _active.stop()


class Robot:
    def __init__(self):
        """Check ID and protocol without configuring outputs or resetting I2C."""
        try:
            import microbit
        except ImportError:
            import os
            if os.uname().machine.split()[0] not in ("LABPLUS_Z20", "LABPLUS_MPYTHON_V3_S3"):
                raise RuntimeError("expected Z20, mPython V3 or micro:bit")
            from mpython import i2c
            self._bus = i2c()
            self._mb = None
        else:
            self._mb = microbit
            self._bus = microbit.i2c
        if self._read(0, 2) != b"\x5a\x14":
            raise OSError("expected LabPlus R1 ID 0x5A protocol 0x14")
        self._pixels = self._ir = self._sonar = None

    def _write(self, reg, *data):
        packet = bytes((reg,) + data)
        if self._mb:
            self._bus.write(0x12, packet)
        elif self._bus.writeto(0x12, packet) != len(packet):
            raise OSError("short R1 write")

    def _read(self, reg, count=1):
        if self._mb:
            self._write(reg)
            data = self._bus.read(0x12, count)
        else:
            data = self._bus.readfrom_mem(0x12, reg, count)
        if len(data) != count:
            raise OSError("short R1 read")
        return data

    def _words(self, reg, count):
        data = self._read(reg, count * 2)
        return tuple(data[i] * 256 + data[i + 1] for i in range(0, len(data), 2))

    def dev_id(self):
        return self._read(0)[0]

    def version(self):
        return self._read(1)[0]

    def _manual(self, reg, wheels):
        global _active
        _active = self
        self._write(0x20, 0)
        self._write(reg, *wheels)

    def motor(self, idx, speed):
        """Left 0 or right 1, signed speed -100..100 percent."""
        self._manual(0x10 + 2 * _check(idx, 1), _wheel(speed))

    def drive(self, left, right):
        """Update both wheels in one transfer, signed percentages."""
        self._manual(0x10, _wheel(left) + _wheel(right))

    def stop(self):
        """Exit PID and coast to a stop."""
        global _active
        self.drive(0, 0)
        _active = None

    def brake(self):
        """Exit PID and actively brake both wheels."""
        self._manual(0x10, (3, 0, 3, 0))

    def servo(self, idx, angle):
        """CH582M channel 0 or 1, 0..180 degrees, None disables pulses."""
        self._write(0x14 + _check(idx, 1), 255 if angle is None else _check(angle, 180))

    def rgb(self, mask1, mask2):
        """Set static headlights. Add red 1, green 2 and blue 4."""
        self._write(0x16, _check(mask1, 7), _check(mask2, 7))
        self._write(0x60, 0)

    def rgb_effect(self, effect, speed=25):
        """Headlight effect 0..7 and interval in 10 ms units."""
        self._write(0x60, _check(effect, 7), _check(speed))

    def rgb_current(self):
        return tuple(self._read(0x62, 2))

    def line_led(self, on):
        self._write(0x18, int(bool(on)))

    def line(self):
        """Five ADC readings from left to right."""
        return self._words(2, 5)

    def line_dig(self):
        """Black line bitmap, bit 0 is the left sensor."""
        return self._read(12)[0] & 31

    def light(self):
        return self._words(0x1a, 2)

    def threshold(self, value=None):
        """Read or set fallback threshold in units of 16 ADC counts."""
        if value is None:
            return self._read(0x19)[0]
        self._write(0x19, _check(value))

    def pid_start(self, base=40, kp=32, ki=2, kd=8, max_corr=60):
        """Start automatic line following. Gains are Q7. Wheels may move."""
        global _active
        params = (_check(base, 100), _check(kp), _check(ki), _check(kd), _check(max_corr, 100))
        self.stop()
        self.line_led(True)
        self._write(0x21, *params)
        _active = self
        self._write(0x20, 1)

    def pid_stop(self):
        self.stop()

    def pid_set_pivot(self, threshold, inner_speed):
        self._write(0x2a, _check(threshold), _check(inner_speed, 100))

    def pid_state(self):
        """Signed position error and steering correction."""
        return tuple(x - 65536 if x >= 32768 else x for x in self._words(0x26, 2))

    def cal_auto_enable(self, on):
        """Allow the chassis button to start automatic rotation for calibration."""
        self._write(0x3d, int(bool(on)))

    def cal_start(self):
        self.stop()
        self._write(0x30, 1)

    def cal_finish(self):
        self._write(0x30, 2)

    def cal_status(self):
        """State and percent. 2 saved, 3 failed, 4 RAM only."""
        return tuple(self._read(0x31, 2))

    def cal_thresholds(self):
        return self._words(0x33, 5)

    def cal_range(self):
        values = self._words(0x40, 10)
        return values[:5], values[5:]

    def factory_reset(self):
        """Erase saved line calibration and restore the global threshold."""
        self._write(0x30, 3)

    def bottom(self, idx, red, green, blue):
        """Set one WS2812B (0..3) or all four (None) on P15."""
        from neopixel import NeoPixel
        color = (_check(red), _check(green), _check(blue))
        indices = range(4) if idx is None else (_check(idx, 3),)
        if self._pixels is None:
            if self._mb:
                pin = self._mb.pin15
            else:
                from machine import Pin
                from mpython import PIN_MAP
                pin = Pin(PIN_MAP["P15"], Pin.OUT)
            self._pixels = NeoPixel(pin, 4)
        for i in indices:
            self._pixels[i] = color
        if self._mb:
            self._pixels.show()
        else:
            self._pixels.write()

    def beep(self, frequency=880, duration_ms=150):
        """Play a blocking tone on P0 with the R1 buzzer switch enabled."""
        _check(frequency, 5000, 100)
        _check(duration_ms, 10000, 1)
        if self._mb:
            import music
            music.pitch(frequency, duration_ms, pin=self._mb.pin0)
        else:
            from machine import Pin, PWM
            from mpython import PIN_MAP
            from time import sleep_ms
            pin = Pin(PIN_MAP["P0"], Pin.OUT, value=0)
            pwm = PWM(pin, freq=frequency, duty_u16=32768)
            try:
                sleep_ms(duration_ms)
            finally:
                pwm.deinit()
                pin.init(Pin.OUT, value=0)

    def distance_cm(self):
        """P14 trigger, P13 echo. OSError on timeout."""
        if self._sonar is None:
            from hcsr04 import HCSR04
            if self._mb:
                self._sonar = HCSR04(self._mb.pin14, self._mb.pin13)
            else:
                from mpython import PIN_MAP
                self._sonar = HCSR04(PIN_MAP["P14"], PIN_MAP["P13"])
        return self._sonar.distance_cm()

    def ir_button(self):
        """Poll P16 for a NEC command. None means no frame."""
        if self._ir is None:
            from ir_remote import IRReceiver
            if self._mb:
                pin = self._mb.pin16
            else:
                from mpython import PIN_MAP
                pin = PIN_MAP["P16"]
            self._ir = IRReceiver(pin, extended=True)
        frame = self._ir.scan()
        return frame[4] if frame[0] else None
