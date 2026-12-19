# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-FileCopyrightText: 2018 labplus
# SPDX-License-Identifier: MIT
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
"""mPython-style interfaces using the board-managed sensor drivers."""
import math


def _board():
    import mpython
    return mpython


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
        self.i2c = _board().i2c()
        _board().imu.init()

    def _readReg(self, reg, nbytes=1):
        return self.i2c.readfrom_mem(self.IIC_ADDR, reg, nbytes)

    def _writeReg(self, reg, value):
        self.i2c.writeto_mem(self.IIC_ADDR, reg, bytes((value,)))

    def get_fw_version(self):
        import time
        self._writeReg(0x0a, 0x10)
        start = time.ticks_ms()
        while not self._readReg(0x2f)[0] & 1:
            if time.ticks_diff(time.ticks_ms(), start) >= 1000:
                raise OSError("QMI8658 command timed out")
            time.sleep_ms(2)
        return self._readReg(0x49, 3)

    class Accelerometer(_Offsets):
        RANGE_2G, RANGE_4G, RANGE_8G, RANGE_16G = 0, 1, 2, 3
        RES_14_BIT, RES_12_BIT, RES_10_BIT = 0, 1, 2

        def __init__(self):
            _board().imu.init()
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
            sensor = _board().imu
            if not sensor.initialized:
                sensor.init()
                if hasattr(self, '_range'):
                    sensor.configure(False, True, self._range)
                if hasattr(self, 'odr'):
                    sensor.configure(False, False, self.odr)
            return sensor

        def _read(self, axis):
            self._driver()
            return _board().imu.read()[axis] / 9.807 + (self.x_offset, self.y_offset, self.z_offset)[axis]

        def get_x(self): return self._read(0)
        def get_y(self): return self._read(1)
        def get_z(self): return self._read(2)

        def roll_pitch_angle(self):
            self._driver()
            values = _board().imu.read()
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
            _board().imu.init()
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
            sensor = _board().imu
            if not sensor.initialized:
                sensor.init()
                if hasattr(self, '_range'):
                    sensor.configure(True, True, self._range >> 4)
                if hasattr(self, 'odr'):
                    sensor.configure(True, False, self.odr)
            return sensor

        def _read(self, axis):
            self._driver()
            return _board().imu.read()[axis + 3] + (self.x_offset, self.y_offset, self.z_offset)[axis]

        def get_x(self): return self._read(0)
        def get_y(self): return self._read(1)
        def get_z(self): return self._read(2)


class Magnetic:
    def __init__(self):
        self.i2c = _board().i2c()
        self.addr, self.product_ID, self.chip = 0x30, 0x10, 2
        _board().magnetometer.init()
        self.raw_x = self.raw_y = self.raw_z = 0
        self.cali_offset_x = self.cali_offset_y = self.cali_offset_z = 0
        self.peeling_x = self.peeling_y = self.peeling_z = 0
        self.is_peeling = 0

    def _get_raw(self):
        x, y, z = _board().magnetometer.read()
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
    _active_gain = None

    def __init__(self, i2c_bus=None, gain=1):
        if i2c_bus is not None and i2c_bus is not _board().i2c():
            raise ValueError("LTR_308ALS uses board I2C0")
        if gain not in (0, 1, 2, 3, 4):
            raise ValueError("invalid light gain")
        self._gain = gain

    def init(self):
        if LTR_308ALS._driver is None:
            import light
            light.init(self._gain)
            LTR_308ALS._driver = light
            LTR_308ALS._active_gain = self._gain
        elif LTR_308ALS._active_gain != self._gain:
            raise OSError("light sensor already initialized with another gain")

    def read(self):
        self.init()
        return round(LTR_308ALS._driver.read()[0], 2)

    def read_raw(self):
        self.init()
        return LTR_308ALS._driver.read()[1]

    def deinit(self):
        if LTR_308ALS._driver is not None:
            LTR_308ALS._driver.deinit()
            LTR_308ALS._driver = None
            LTR_308ALS._active_gain = None
