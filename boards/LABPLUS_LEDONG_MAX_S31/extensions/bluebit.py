# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Bluebit sensors using the S31 shared bus and calibrated connector inputs."""
import time
import mpython
from forece import Forece
from solar import SolarPanel
from ATGM336H_5N import GPS, BDS
from max30102 import MAX30102
from weather import WEATHER
from pm25 import PM25
from paj7620 import PAJ7620
from apds9960 import Gesture


class _Sensor:
    def __init__(self, i2c=mpython.i2c):
        self.i2c = i2c

    def _sample(self, address, command, delay):
        self.i2c.writeto(address, bytes([command]))
        time.sleep_ms(delay)
        first, second = self.i2c.readfrom(address, 2)
        return first * 256 + second


class SHT20(_Sensor):
    def temperature(self):
        return (self._sample(0x40, 0xf3, 100) & 0xfffc) * 175.72 / 65536 - 46.85

    def humidity(self):
        return (self._sample(0x40, 0xf5, 40) & 0xfffc) * 125 / 65536 - 6


class AmbientLight(_Sensor):
    def getLight(self):
        return int(self._sample(0x23, 0x10, 180) / 1.2)


class Ultrasonic(_Sensor):
    def distance(self):
        self.i2c.writeto(0x0b, b"\x01")
        time.sleep_ms(2)
        lo, hi = self.i2c.readfrom(0x0b, 2)
        return min(200, (lo + 256 * hi) / 10)


class _Analog:
    active_high = True

    def __init__(self, pin):
        self.pin = mpython.MPythonPin(pin, mpython.PinMode.ANALOG)

    def get_raw_val(self):
        return self.pin.read_analog()

    def set_threshold(self, threshold):
        if not 0 <= threshold <= 4095:
            raise ValueError("expected 0-4095")
        self.threshold = threshold

    def detect(self):
        value = self.get_raw_val()
        return value >= self.threshold if self.active_high else value <= self.threshold


class GasSensor(_Analog):
    threshold = 2000


class IRObstacle(_Analog):
    threshold = 1500
    active_high = False


class WaterLevelSensor(_Analog):
    threshold = 1500


class SoilHumiditySensor(_Analog):
    threshold = 2500
    active_high = False


class DelveBit:
    def __init__(self, address, i2c=mpython.i2c):
        self.address = address
        self.i2c = i2c

    def common_measure(self):
        import struct
        return struct.unpack(">h", self.i2c.readfrom(self.address, 2))[0] / 100


class Scan_Rfid:
    def __init__(self, i2c=mpython.i2c):
        from mfrc import Rfid
        self.rf = Rfid(i2c)

    def scanning(self):
        return self.rf if self.rf.get_serial_num() is not None else None


Scan_Rfid_Edu = Scan_Rfid
