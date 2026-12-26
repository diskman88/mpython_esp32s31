# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Lazy access to the Labplus mPython V3 buttons and sensors."""

# Translate case labels once. All machine and driver calls use native GPIOs.
PIN_MAP = {
    "P0": 1, "P1": 2, "P2": 3, "P3": 4, "P4": 5, "P5": 0,
    "P6": 7, "P7": 8, "P8": 15, "P9": 16, "P10": 6, "P11": 46,
    "P12": 21, "P13": 17, "P14": 18, "P15": 48, "P16": 47,
    "P19": 43, "P20": 44,
}
BUZZER_PIN = 21
IMU_INT_PIN = 45


def _gpio(pin):
    # A/B, sound, RGB, buzzer and I2C0 share expansion contacts.
    if type(pin) is not int or pin not in PIN_MAP.values() or pin in (0, 6, 8, 21, 46, 43, 44):
        raise ValueError("expected a free mPython V3 expansion GPIO")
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


class _Input:
    def __init__(self, gpio, touch=False):
        self._pin = gpio
        self._touch = touch
        self._input = None

    def read(self):
        if self._input is None:
            from machine import Pin
            pin = Pin(self._pin)
            if self._touch:
                from machine import TouchPad
                self._input = TouchPad(pin)
            else:
                from machine import ADC
                self._input = ADC(pin, atten=ADC.ATTN_11DB)
        return self._input.read()


rgb = _RGB()
sound = _Input(PIN_MAP["P10"])
touchpad_p = _Input(9, True)
touchpad_y = _Input(10, True)
touchpad_t = _Input(11, True)
touchpad_h = _Input(12, True)
touchpad_o = _Input(13, True)
touchpad_n = _Input(14, True)


def deinit():
    """Stop the three I2C sensors and leave the shared bus available."""
    try:
        light.deinit()
    finally:
        try:
            magnetometer.deinit()
        finally:
            imu.deinit()
