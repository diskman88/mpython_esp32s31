# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-FileCopyrightText: 2018 labplus
# SPDX-License-Identifier: Apache-2.0 AND MIT
# MOTION and Magnetic interfaces and their calibration conventions are adapted
# from labplus mPython's MIT-licensed board module. The light interface is an
# independent adaptation of this board's existing LTR-308ALS driver.
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to
# deal in the Software without restriction, including without limitation the
# rights to use, copy, modify, merge, publish, distribute, sublicense, and/or
# sell copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
"""Lazy access to the Ledong Max board peripherals."""
import math


class _BoardDevice:
    """Construct a shared driver on first use, without owning I2C0."""
    def __init__(self, module, name):
        self._module = module
        self._name = name
        self._driver = None

    @property
    def initialized(self):
        return self._driver is not None

    def init(self, *args):
        if self._driver is None:
            factory = getattr(__import__(self._module), self._name)
            self._driver = factory(i2c(), *args)
        elif args:
            raise OSError("peripheral already initialized")

    def __getattr__(self, name):
        self.init()
        return getattr(self._driver, name)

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
            self._driver = rfid.Reader()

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


imu = _BoardDevice("qmi8658", "QMI8658")
magnetometer = _BoardDevice("mmc5603", "MMC5603")
barometer = _BoardDevice("spl06", "SPL06")
rfid = _RFID()
_board_controller = _BoardDevice("stm8", "STM8")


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


# Case labels are strings. Numbers passed to machine and drivers are native GPIOs.
PIN_MAP = {
    "P0": 42, "P1": 43, "P2": 44, "P3": 45, "P4": 46, "P6": 47,
    "P5": 61, "P19": 24, "P20": 25,
}


class _BoardI2C:
    scl = PIN_MAP["P19"]
    sda = PIN_MAP["P20"]

    def __call__(self):
        from machine import I2C
        return I2C(0)

    def __getattr__(self, name):
        return getattr(self(), name)


i2c = _BoardI2C()


# Board units, calibration and mPython compatibility.
class _Offsets:
    def _init_offsets(self, namespace, limit):
        self._namespace = namespace
        self._limit = limit
        self.x_offset = self.y_offset = self.z_offset = 0
        self.get_nvs_offset()

    def get_nvs_offset(self):
        from esp32 import NVS
        try:
            nvs = NVS(self._namespace)
        except OSError:
            return
        for key in ('x', 'y', 'z'):
            try:
                setattr(self, key + '_offset', nvs.get_i32(key) / 100000)
            except OSError:
                pass

    def set_nvs_offset(self, key, value):
        from esp32 import NVS
        if key not in ('x', 'y', 'z') or not -self._limit <= value <= self._limit:
            raise ValueError("invalid offset")
        nvs = NVS(self._namespace)
        nvs.set_i32(key, int(value * 100000))
        nvs.commit()

    def set_offset(self, x=None, y=None, z=None):
        for value in (x, y, z):
            if value is not None and not -self._limit <= value <= self._limit:
                raise ValueError("offset out of range")
        for key, value in (('x', x), ('y', y), ('z', z)):
            if value is not None:
                self.set_nvs_offset(key, value)
                setattr(self, key + '_offset', value)


class MOTION:
    IIC_ADDR = 0x6b

    def __init__(self):
        self.i2c = i2c()
        imu.init()

    def get_fw_version(self):
        return imu.get_fw_version()

    class Accelerometer(_Offsets):
        RANGE_2G, RANGE_4G, RANGE_8G, RANGE_16G = 0, 1, 2, 3
        RES_14_BIT, RES_12_BIT, RES_10_BIT = 0, 1, 2

        def __init__(self):
            imu.init()
            self._init_offsets('offset_a', 16)
            self.wom = None
            self.set_range(self.RANGE_2G)

        def set_range(self, value):
            if value not in (0, 1, 2, 3):
                raise ValueError("invalid accelerometer range")
            self._driver().configure(False, True, value)
            self._range = value
            self.FS = 2 << value

        def set_resolution(self, resolution):
            self._driver().configure(False, False, resolution)
            self.odr = resolution

        def _driver(self):
            sensor = imu
            if not sensor.initialized:
                sensor.init()
                if hasattr(self, '_range'):
                    sensor.configure(False, True, self._range)
                if hasattr(self, 'odr'):
                    sensor.configure(False, False, self.odr)
            return sensor

        def _read(self, axis):
            return self._driver().read()[axis] / 9.807 + (self.x_offset, self.y_offset, self.z_offset)[axis]

        def get_x(self): return self._read(0)
        def get_y(self): return self._read(1)
        def get_z(self): return self._read(2)

        def roll_pitch_angle(self):
            values = self._driver().read()
            x = values[0] / 9.807 + self.x_offset
            y = values[1] / 9.807 + self.y_offset
            z = -(values[2] / 9.807 + self.z_offset)
            magnitude = math.sqrt(x * x + y * y + z * z)
            if magnitude == 0:
                raise ValueError("zero acceleration vector")
            return math.degrees(-math.asin(y / magnitude)), math.degrees(math.atan2(x, z))

        def wom_config(self):
            raise NotImplementedError("QMI8658 interrupt is not connected on this board")

        def irq(self, arg):
            raise NotImplementedError("QMI8658 interrupt is not connected on this board")

    class Gyroscope(_Offsets):
        RANGE_16_DPS, RANGE_32_DPS, RANGE_64_DPS, RANGE_128_DPS = 0x00, 0x10, 0x20, 0x30
        RANGE_256_DPS, RANGE_512_DPS, RANGE_1024_DPS, RANGE_2048_DPS = 0x40, 0x50, 0x60, 0x70

        def __init__(self):
            imu.init()
            self._init_offsets('offset_g', 4096)
            self.set_range(self.RANGE_256_DPS)

        def set_range(self, value):
            if value not in (0x00, 0x10, 0x20, 0x30, 0x40, 0x50, 0x60, 0x70):
                raise ValueError("invalid gyroscope range")
            self._driver().configure(True, True, value >> 4)
            self._range = value
            self.FS = 16 << (value >> 4)

        def set_ODR(self, odr):
            self._driver().configure(True, False, odr)
            self.odr = odr

        def _driver(self):
            sensor = imu
            if not sensor.initialized:
                sensor.init()
                if hasattr(self, '_range'):
                    sensor.configure(True, True, self._range >> 4)
                if hasattr(self, 'odr'):
                    sensor.configure(True, False, self.odr)
            return sensor

        def _read(self, axis):
            return self._driver().read()[axis + 3] + (self.x_offset, self.y_offset, self.z_offset)[axis]

        def get_x(self): return self._read(0)
        def get_y(self): return self._read(1)
        def get_z(self): return self._read(2)


class Magnetic:
    def __init__(self):
        self.i2c = i2c()
        self.addr, self.product_ID, self.chip = 0x30, 0x10, 2
        magnetometer.init()
        self.raw_x = self.raw_y = self.raw_z = 0
        self.cali_offset_x = self.cali_offset_y = self.cali_offset_z = 0
        self.peeling_x = self.peeling_y = self.peeling_z = 0
        self.is_peeling = 0

    def _get_raw(self):
        x, y, z = magnetometer.read()
        self.raw_x, self.raw_y, self.raw_z = (x / 0.00625 + 524288, y / 0.00625 + 524288, z / 0.00625 + 524288)

    def _values(self):
        self._get_raw()
        return (-0.0625 * (self.raw_x - (self.cali_offset_x or 524288)),
                -0.0625 * (self.raw_y - (self.cali_offset_y or 524288)),
                0.0625 * (self.raw_z - (self.cali_offset_z or 524288)))

    def get_x(self): return self._values()[0]
    def get_y(self): return self._values()[1]
    def get_z(self): return self._values()[2]

    def peeling(self):
        self._get_raw()
        self.peeling_x, self.peeling_y, self.peeling_z = self.raw_x, self.raw_y, self.raw_z
        self.is_peeling = 1

    def clear_peeling(self):
        self.peeling_x = self.peeling_y = self.peeling_z = 0
        self.is_peeling = 0

    def get_field_strength(self):
        if self.is_peeling:
            self._get_raw()
            values = ((self.raw_x - self.peeling_x) * 0.0625,
                      (self.raw_y - self.peeling_y) * 0.0625,
                      (self.raw_z - self.peeling_z) * 0.0625)
        else:
            values = self._values()
        return math.sqrt(sum(v * v for v in values))

    def get_heading(self):
        x, y, _ = self._values()
        return math.degrees(math.atan2(y, -x)) + 183

    def calibrate(self):
        import time
        import display
        import image
        lcd = display.Display()
        try:
            img = image.Image(lcd.width(), lcd.height(), image.RGB565)
            minimum = [float('inf')] * 3
            maximum = [float('-inf')] * 3
            for title, axes in (('步骤1：平放，水平旋转几周', (0, 1)), ('步骤2：竖起，前后翻转几周', (2,))):
                img.draw_rectangle(0, 0, lcd.width(), lcd.height(), color=0xffff, fill=True)
                img.draw_string_utf8(20, 190, title, color=0xf800, auto_wrap=True)
                lcd.write(img, fit=False)
                start = time.ticks_ms()
                while time.ticks_diff(time.ticks_ms(), start) < 15000:
                    self._get_raw()
                    raw = (self.raw_x, self.raw_y, self.raw_z)
                    for axis in axes:
                        minimum[axis] = min(minimum[axis], raw[axis])
                        maximum[axis] = max(maximum[axis], raw[axis])
                    time.sleep_ms(100)
            self.cali_offset_x, self.cali_offset_y, self.cali_offset_z = [(minimum[i] + maximum[i]) / 2 for i in range(3)]
            img.draw_rectangle(0, 0, lcd.width(), lcd.height(), color=0xffff, fill=True)
            img.draw_string_utf8(20, 20, '校准完成！', color=0xf800)
            lcd.write(img, fit=False)
            time.sleep_ms(1000)
        finally:
            lcd.deinit()


class LTR_308ALS:
    _driver = None

    def __init__(self, i2c_bus=None, gain=1):
        if gain not in (0, 1, 2, 3, 4):
            raise ValueError("invalid light gain")
        self._gain = gain
        self._bus = i2c_bus
        self._external = None

    def init(self):
        from ltr308 import LTR308
        if self._bus is not None and self._bus is not i2c():
            if self._external is None:
                self._external = LTR308(self._bus, self._gain)
        elif LTR_308ALS._driver is None:
            LTR_308ALS._driver = LTR308(i2c(), self._gain)
        elif LTR_308ALS._driver.gain != self._gain:
            raise OSError("light sensor already initialized with another gain")

    def _sample(self):
        self.init()
        return (self._external or LTR_308ALS._driver).read()

    def read(self):
        return round(self._sample()[0], 2)

    def read_raw(self):
        return self._sample()[1]

    def deinit(self):
        if self._external is not None:
            self._external.deinit()
            self._external = None
        elif LTR_308ALS._driver is not None and (self._bus is None or self._bus is i2c()):
            LTR_308ALS._driver.deinit()
            LTR_308ALS._driver = None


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
    """Validate an expansion GPIO. Never reinterpret an integer as a P label."""
    if type(pin) is not int or pin not in PIN_MAP.values() or pin in (61, 24, 25):
        raise ValueError("expected expansion GPIO42..47")
    return pin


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
