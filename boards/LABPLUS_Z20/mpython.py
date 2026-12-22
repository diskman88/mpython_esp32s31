# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Lazy access to the Labplus Z20 buttons and sensors."""

# Translate case labels once. All machine and driver calls use native GPIOs.
PIN_MAP = {
    "P0": 1, "P1": 2, "P2": 3, "P3": 4, "P4": 5, "P5": 0,
    "P6": 7, "P7": 8, "P8": 15, "P9": 16, "P10": 6, "P11": 46,
    "P13": 17, "P14": 18, "P15": 48, "P16": 47,
    "P19": 43, "P20": 44,
}
BUZZER_PIN = 21
IMU_INT_PIN = 45


def _gpio(pin):
    # A/B and I2C0 share expansion contacts.
    if type(pin) is not int or pin not in PIN_MAP.values() or pin in (0, 46, 43, 44):
        raise ValueError("expected a free Z20 expansion GPIO")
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


imu = _Sensor("sc7u22", "SC7U22")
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


def deinit():
    """Stop both sensors without releasing the board's shared I2C0."""
    try:
        magnetometer.deinit()
    finally:
        imu.deinit()
