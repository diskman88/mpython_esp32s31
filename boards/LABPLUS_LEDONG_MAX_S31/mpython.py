# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Lazy access to the Ledong Max S31 board's existing peripheral drivers."""


class _IMU:
    def __init__(self):
        self._driver = None

    @property
    def initialized(self):
        return self._driver is not None

    def init(self, *args):
        if self._driver is not None:
            if args:
                raise OSError("peripheral already initialized")
            return
        import imu
        imu.init(*args)
        self._driver = imu
        self._settling = True

    def read(self):
        self.init()
        if self._settling:
            # Allow the QMI8658 to produce a sample after startup/range setup.
            import time
            time.sleep(0.05)
            self._settling = False
        return self._driver.read()

    def configure(self, gyro, is_range, value):
        self.init()
        self._driver.configure(gyro, is_range, value)

    def deinit(self):
        if self._driver is not None:
            self._driver.deinit()
            self._driver = None


class _Magnetometer:
    def __init__(self):
        self._driver = None

    def init(self):
        if self._driver is None:
            import magnetometer
            magnetometer.init()
            self._driver = magnetometer

    def read(self):
        self.init()
        return self._driver.read()

    def deinit(self):
        if self._driver is not None:
            self._driver.deinit()
            self._driver = None


class _Barometer:
    def __init__(self):
        self._driver = None

    def init(self, *args):
        if self._driver is not None:
            if args:
                raise OSError("peripheral already initialized")
            return
        import barometer
        barometer.init(*args)
        self._driver = barometer
        # SPL06 starts continuous conversions at 4 Hz. Before the first
        # conversion the compensated result can look like a valid pressure.
        import time
        time.sleep(0.26)

    def read(self):
        self.init()
        return self._driver.read()

    def deinit(self):
        if self._driver is not None:
            self._driver.deinit()
            self._driver = None


class _RFID:
    def __init__(self):
        self._driver = None

    def init(self):
        if self._driver is None:
            import rfid
            rfid.init()
            self._driver = rfid

    def deinit(self):
        if self._driver is not None:
            self._driver.deinit()
            self._driver = None

    def uid(self):
        self.init()
        return self._driver.uid()

    def wallet_open(self, uid, block, key, initial_balance, key_b=False):
        self.init()
        return self._driver.wallet_open(uid, block, key, initial_balance, key_b)

    def wallet_balance(self, uid, block, key, key_b=False):
        self.init()
        return self._driver.wallet_balance(uid, block, key, key_b)

    def wallet_recharge(self, uid, block, key, amount, key_b=False):
        self.init()
        return self._driver.wallet_recharge(uid, block, key, amount, key_b)

    def wallet_debit(self, uid, block, key, amount, key_b=False):
        self.init()
        return self._driver.wallet_debit(uid, block, key, amount, key_b)


class _BoardController:
    def __init__(self):
        self._driver = None

    def init(self):
        if self._driver is None:
            import shield
            shield.init()
            self._driver = shield

    def deinit(self):
        if self._driver is not None:
            self._driver.deinit()
            self._driver = None

    def battery_mv(self):
        self.init()
        return self._driver.battery_mv()

    def set_motor(self, number, speed):
        self.init()
        self._driver.set_motor(number, speed)

    def power_off(self):
        self.init()
        self._driver.power_off()


imu = _IMU()
magnetometer = _Magnetometer()
barometer = _Barometer()
rfid = _RFID()
_board_controller = _BoardController()


class _Battery:
    def voltage(self):
        """Return battery voltage in millivolts."""
        return _board_controller.battery_mv()


class _Motor:
    def set_speed(self, number, speed):
        """Set motor 1 or 2 to a signed speed from -100 to 100."""
        _board_controller.set_motor(number, speed)


battery = _Battery()
motor = _Motor()


def power_off():
    """Request board power-off from the onboard controller."""
    _board_controller.power_off()


def uuid():
    """Return the factory device ID as an uppercase hexadecimal string."""
    import binascii
    import machine
    return binascii.hexlify(machine.unique_id()).decode().upper()


def numberMap(inputNum, bMin, bMax, cMin, cMax):
    """Linear mapping, including extrapolation and reversed intervals."""
    return cMin + (inputNum - bMin) * (cMax - cMin) / (bMax - bMin)


class _BoardI2C:
    def __call__(self):
        from machine import I2C
        return I2C(0)

    def __getattr__(self, name):
        return getattr(self(), name)


i2c = _BoardI2C()


from ledong_sensors import MOTION, Magnetic, LTR_308ALS


class _LazyPeripheral:
    def __init__(self, factory):
        self._factory = factory
        self._instance = None

    def __getattr__(self, name):
        if self._instance is None:
            self._instance = self._factory()
        return getattr(self._instance, name)


motion = _LazyPeripheral(MOTION)
accelerometer = _LazyPeripheral(MOTION.Accelerometer)
gyroscope = _LazyPeripheral(MOTION.Gyroscope)
magnetic = _LazyPeripheral(Magnetic)
light = LTR_308ALS()


def _gpio(pin):
    """Accept expansion GPIO numbers or ESP32 machine.Pin singletons."""
    if type(pin) is int:
        if 42 <= pin <= 47:
            return pin
    else:
        from machine import Pin
        if type(pin) is Pin:
            for gpio in range(42, 48):
                if pin is Pin(gpio):
                    return gpio
    raise ValueError("expected expansion GPIO42..47")


class PinMode:
    IN = 1
    OUT = 2
    PWM = 3
    ANALOG = 4
    OUT_DRAIN = 5


class MPythonPin:
    """Expansion IO using native machine.Pin GPIO numbering."""
    def __init__(self, pin, mode=PinMode.IN, pull=None, *, initial=None):
        from machine import Pin
        if type(mode) is not int or not 1 <= mode <= PinMode.OUT_DRAIN:
            raise ValueError("invalid pin mode")
        self.id = _gpio(pin)
        if initial is not None and (mode != PinMode.OUT or initial not in (0, 1) or pull is not None):
            raise ValueError("initial requires digital output without pull")
        self.mode = mode
        self.Pin = None
        self.pwm = None
        self._closed = False
        if initial is not None:
            self.Pin = Pin(self.id, Pin.OUT, value=initial)
        elif mode != PinMode.ANALOG:
            pin_mode = Pin.OUT if mode == PinMode.OUT else (Pin.OPEN_DRAIN if mode == PinMode.OUT_DRAIN else Pin.IN)
            self.Pin = Pin(self.id, pin_mode) if pull is None else Pin(self.id, pin_mode, pull)
        if mode == PinMode.PWM:
            from machine import PWM
            self.pwm = PWM(self.Pin, freq=1000, duty=0)

    def _check(self, *modes):
        if self._closed:
            raise ValueError("pin is deinitialized")
        if self.mode not in modes:
            raise TypeError("operation is not supported in this pin mode")

    def irq(self, handler=None, trigger=None):
        self._check(PinMode.IN)
        if trigger is None:
            from machine import Pin
            trigger = Pin.IRQ_RISING
        return self.Pin.irq(handler=handler, trigger=trigger)

    def read_digital(self):
        self._check(PinMode.IN)
        return self.Pin.value()

    def write_digital(self, value):
        self._check(PinMode.OUT, PinMode.OUT_DRAIN)
        self.Pin.value(value)

    def read_analog_mv(self):
        self._check(PinMode.ANALOG)
        import _ledong_adc
        return _ledong_adc.read_mv(self.id)

    def read_analog(self):
        # The S31 ADC returns a non-linear comparator vector. Scale the
        # calibrated 0–2 V reading to mPython's 12-bit range instead.
        mv = self.read_analog_mv()
        return min(4095, max(0, (mv * 4095 + 1000) // 2000))

    def write_analog(self, duty, freq=1000):
        self._check(PinMode.PWM)
        self.pwm.freq(freq)
        self.pwm.duty(duty)

    def deinit(self):
        if not self._closed:
            if self.mode == PinMode.IN:
                self.Pin.irq(handler=None)
            elif self.pwm is not None:
                self.pwm.deinit()
            self._closed = True


class Button:
    """GPIO button with the mPython press counters and event callbacks."""
    def __init__(self, pin_num, reverse=False, *, active_low=None, pull=None):
        from machine import Pin
        if active_low is None:
            active_low = not reverse
        if pull is None:
            pull = Pin.PULL_UP
        if type(pin_num) is not int or pin_num != 61:
            pin_num = _gpio(pin_num)
        self._pin = Pin(pin_num, Pin.IN, pull)
        self._active_low = bool(active_low)
        self._stable_level = self._pin.value()
        self._debouncing = False
        self._pressed_count = 0
        self._was_pressed = False
        self.event_pressed = None
        self.event_released = None
        self._pin.irq(trigger=Pin.IRQ_FALLING | Pin.IRQ_RISING, handler=self._handle_irq)

    def _handle_irq(self, pin):
        import time
        from micropython import schedule
        if self._debouncing:
            return
        self._debouncing = True
        try:
            level = pin.value()
            time.sleep_ms(10)
            if pin.value() != level or level == self._stable_level:
                return
            self._stable_level = level
            if level == (0 if self._active_low else 1):
                self._was_pressed = True
                if self._pressed_count < 100:
                    self._pressed_count += 1
                callback = self.event_pressed
            else:
                callback = self.event_released
            if callback is not None:
                schedule(callback, pin)
        finally:
            self._debouncing = False

    def value(self):
        return self._pin.value()

    def is_pressed(self):
        level = self._pin.value()
        return level == (0 if self._active_low else 1)

    def was_pressed(self):
        pressed = self._was_pressed
        self._was_pressed = False
        return pressed

    def get_presses(self):
        count = self._pressed_count
        self._pressed_count = 0
        return count

    def status(self):
        return 1 if self._pin.value() == 0 else 0

    def irq(self, *args, **kwargs):
        return self._pin.irq(*args, **kwargs)


button_a = Button(61)


def deinit():
    """Release board peripherals initialized through this module."""
    error = None
    for device in (_board_controller, rfid, barometer, light, magnetometer, imu):
        try:
            device.deinit()
        except Exception as exc:
            if error is None:
                error = exc
    for device in (motion, accelerometer, gyroscope, magnetic):
        device._instance = None
    if error is not None:
        raise error
