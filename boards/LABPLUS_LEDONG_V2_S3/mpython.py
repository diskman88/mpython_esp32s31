# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Lazy access to the Labplus Ledong V2 buttons and sensors."""

# Translate case labels once. All machine and driver calls use native GPIOs.
PIN_MAP = {
    "P0": 1, "P1": 2, "P2": 3, "P3": 4, "P4": 5, "P5": 0,
    "P6": 7, "P7": 16, "P8": 8, "P9": 9, "P10": 6, "P11": 46,
    "P12": 21, "P13": 17, "P14": 18, "P15": 48, "P16": 47,
    "P19": 43, "P20": 44,
}
BUZZER_PIN = 21
IMU_INT_PIN = 45


def _gpio(pin):
    # A/B, sound, RGB, DVP, buzzer and I2C0 share expansion contacts.
    if type(pin) is not int or pin not in PIN_MAP.values() or pin in (0, 6, 16, 17, 18, 21, 43, 44, 46, 47, 48):
        raise ValueError("expected a free Ledong V2 expansion GPIO")
    return pin


def _prepare_servo():
    # Keep the buzzer input low before enabling servo PWM to avoid audio noise.
    from machine import Pin
    Pin(BUZZER_PIN, Pin.OUT, value=0)


def uuid():
    import binascii
    import machine
    return binascii.hexlify(machine.unique_id()).decode().upper()


class _BoardI2C:
    scl = PIN_MAP["P19"]
    sda = PIN_MAP["P20"]

    def __call__(self):
        from machine import I2C
        return I2C(0)

    def __getattr__(self, name):
        return getattr(self(), name)


i2c = _BoardI2C()


class _Sensor:
    def __init__(self, module, name):
        self._module = module
        self._name = name
        self._driver = None

    @property
    def initialized(self):
        return self._driver is not None

    def init(self):
        if self._driver is None:
            factory = getattr(__import__(self._module), self._name)
            self._driver = factory(i2c())

    def read(self):
        self.init()
        return self._driver.read()

    def deinit(self):
        if self._driver is not None:
            self._driver.deinit()
            self._driver = None


imu = _Sensor("qmi8658", "QMI8658")
light = _Sensor("ltr308", "LTR308")
magnetometer = _Sensor("mmc5603", "MMC5603")


class _Button:
    def __init__(self, gpio):
        self._gpio = gpio
        self._pin = None

    def value(self):
        if self._pin is None:
            from machine import Pin
            self._pin = Pin(self._gpio, Pin.IN, Pin.PULL_UP)
        return self._pin.value()

    def is_pressed(self):
        return self.value() == 0

    def status(self):
        return int(self.is_pressed())


button_a = _Button(PIN_MAP["P5"])
button_b = _Button(PIN_MAP["P11"])


class _RGB:
    def __init__(self):
        self._pixels = None

    def _strip(self):
        if self._pixels is None:
            from machine import Pin
            from neopixel import NeoPixel
            self._pixels = NeoPixel(Pin(PIN_MAP["P7"], Pin.OUT), 3)
        return self._pixels

    def __getitem__(self, index):
        return self._strip()[index]

    def __setitem__(self, index, color):
        self._strip()[index] = color

    def fill(self, color):
        self._strip().fill(color)

    def write(self):
        self._strip().write()


class _Sound:
    def __init__(self):
        self._adc = None

    def read(self):
        if self._adc is None:
            from machine import Pin, ADC
            self._adc = ADC(Pin(PIN_MAP["P10"]), atten=ADC.ATTN_11DB)
        return self._adc.read()


def touch_keys():
    """Return the currently pressed letters in PYTHON order from one FT6146 report."""
    report = i2c().readfrom_mem(0x38, 0x01, 14)
    if len(report) != 14 or (report[1] & 15) > 2:
        raise OSError("invalid FT6146 report")
    if not report[1] & 15:
        return ""
    pressed = 0
    for base in (2, 8):
        if report[base] >> 6 in (0, 2) and report[base + 2] >> 4 < 2:
            index = ((report[base + 2] & 15) << 8 | report[base + 3]) - 4000
            if 0 <= index <= 5:
                pressed |= 1 << index
    return "".join(key for i, key in enumerate("PYTHON") if pressed & (32 >> i))


class _TouchKey:
    def __init__(self, key):
        self._key = key

    def read(self):
        return int(self._key in touch_keys())


rgb = _RGB()
sound = _Sound()
touchpad_p = _TouchKey("P")
touchpad_y = _TouchKey("Y")
touchpad_t = _TouchKey("T")
touchpad_h = _TouchKey("H")
touchpad_o = _TouchKey("O")
touchpad_n = _TouchKey("N")


class _Motor:
    def __init__(self):
        self._driver = None

    def set_speed(self, number, speed):
        """Set M1 or M2 to -100..100, zero stops."""
        if self._driver is None:
            from stm8 import STM8
            self._driver = STM8(i2c())
        self._driver.set_motor(number, speed)

    def deinit(self):
        if self._driver is not None:
            self._driver.deinit()
            self._driver = None


class _Battery:
    def voltage(self):
        """Read STM8 battery voltage in millivolts."""
        from stm8 import STM8
        return STM8(i2c()).battery_mv()


battery = _Battery()
motor = _Motor()


def deinit():
    """Stop active motors and sensors without releasing the shared bus."""
    try:
        motor.deinit()
    finally:
        try:
            light.deinit()
        finally:
            try:
                magnetometer.deinit()
            finally:
                imu.deinit()
