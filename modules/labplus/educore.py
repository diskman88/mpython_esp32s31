# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Educational adapters. Importing does not open a display, radio or bus."""
import mpython as board
from mpython import numberMap, uuid
from machine import ADC, PWM, Pin
from siot import MqttClient
from mpython import _gpio


def _shared_i2c(sda, scl):
    if sda is None and scl is None:
        return True
    return (type(sda) is int and type(scl) is int and
            sda == board.i2c.sda and scl == board.i2c.scl)


class pin:
    def __init__(self, pin):
        self.pin_num = _gpio(pin)
        self._port = None

    def _use(self, mode):
        if self._port is None or self._mode != mode:
            self.deinit()
            if mode is ADC:
                self._port = ADC(Pin(self.pin_num))
            elif mode is PWM:
                self._port = PWM(Pin(self.pin_num), freq=1000, duty=0)
            else:
                self._port = Pin(self.pin_num, mode)
            self._mode = mode
        return self._port

    def read_digital(self):
        return self._use(Pin.IN).value()

    def write_digital(self, value):
        self._use(Pin.OUT).value(value)

    def read_analog(self):
        return self._use(ADC).read()

    def write_analog(self, value=0, freq=5000):
        if not 0 <= value <= 1023 or freq <= 0:
            raise ValueError("invalid PWM")
        pwm = self._use(PWM)
        pwm.freq(freq)
        pwm.duty(value)

    def irq(self, handler=None, trigger=None):
        return self._use(Pin.IN).irq(handler=handler, trigger=Pin.IRQ_RISING if trigger is None else trigger)

    def deinit(self):
        if self._port is not None:
            if self._mode == Pin.IN:
                self._port.irq(handler=None)
            elif self._mode in (PWM, ADC):
                self._port.deinit()
            self._port = None


class button:
    a = "a"

    def __init__(self, _type="a"):
        if _type == "b":
            raise ValueError("no onboard button B")
        self._button = board.button_a if _type == "a" else board.Button(_gpio(_type))
        self._callback = None

    def status(self):
        return self._button.status()

    @property
    def event_pressed(self):
        return self._callback

    @event_pressed.setter
    def event_pressed(self, func):
        self._callback = func
        self._button.event_pressed = None if func is None else lambda _: func()


class light:
    def __init__(self, pin=None):
        self._input = ADC(Pin(_gpio(pin))) if pin is not None else None

    def read(self):
        return board.light.read() if self._input is None else self._input.read()


class sound:
    def __init__(self, pin=None):
        if pin is None:
            raise ValueError("external analog sound sensor required")
        self._input = ADC(Pin(_gpio(pin)))

    def read(self):
        return self._input.read()


class accelerometer:
    def __init__(self):
        self._last = None

    def X(self):
        return board.accelerometer.get_x()

    def Y(self):
        return board.accelerometer.get_y()

    def Z(self):
        return board.accelerometer.get_z()

    x = X
    y = Y
    z = Z

    def shake(self):
        previous = self._last
        self._last = (self.X(), self.Y(), self.Z())
        return previous is not None and sum((a - b) ** 2 for a, b in zip(self._last, previous)) > 1


Accelerometer = accelerometer


class pressure:
    def __init__(self, sda=None, scl=None):
        if not _shared_i2c(sda, scl):
            raise ValueError("onboard pressure sensor uses I2C0")

    def read(self):
        return board.barometer.read()[1] / 100


class compass:
    def direction(self):
        return board.magnetic.get_heading()

    def adjust(self):
        board.magnetic.calibrate()


class servo:
    def __init__(self, pin):
        from servo import Servo
        self._driver = Servo(pin)

    def angle(self, value):
        self._driver.write_angle(value)

    def deinit(self):
        self._driver.deinit()


class parrot:
    M1 = 1
    M2 = 2

    def __init__(self, motor):
        if motor not in (1, 2):
            raise ValueError("expected M1 or M2")
        self._motor = motor

    def speed(self, speed):
        if not -100 <= speed <= 100:
            raise ValueError("invalid speed")
        board.motor.set_speed(self._motor, int(speed))


class ultrasonic:
    def __init__(self, *, trig=None, echo=None, sda=None, scl=None):
        if trig is not None or echo is not None:
            if sda is not None or scl is not None:
                raise ValueError("choose either pulse or I2C")
            from hcsr04 import HCSR04
            self.distance = HCSR04(_gpio(trig), _gpio(echo)).distance_cm
        else:
            if (sda is not None or scl is not None) and not _shared_i2c(sda, scl):
                raise ValueError("expected I2C0")
            from ultrasonic import Ultrasonic
            self.distance = Ultrasonic(board.i2c()).distance


class OLED:
    def __init__(self):
        self._lcd = None
        self._img = None

    def print(self, _str):
        if self._lcd is None:
            import display
            import image
            lcd = display.Display()
            try:
                self._img = image.Image(lcd.width(), lcd.height(), image.RGB565)
            except Exception:
                lcd.deinit()
                raise
            self._lcd = lcd
        self._img.clear()
        for index, line in enumerate(str(_str).split("\n")):
            self._img.draw_string_utf8(0, 24 * index, line, color=0xffff, auto_wrap=True)
        self._lcd.write(self._img, fit=False)

    def clear(self):
        self.print("")

    def deinit(self):
        if self._lcd is not None:
            self._lcd.deinit()
            self._lcd = None
            self._img = None


class WiFi:
    def _driver(self):
        import network
        return network.WLAN(network.STA_IF)

    def connect(self, ssid, psd, timeout=10000):
        import time
        if timeout < 0:
            raise ValueError("timeout must be non-negative")
        sta = self._driver()
        sta.active(True)
        if sta.isconnected():
            if sta.config("ssid") == ssid:
                return
            sta.disconnect()
        sta.connect(ssid, psd)
        start = time.ticks_ms()
        while not sta.isconnected():
            if time.ticks_diff(time.ticks_ms(), start) >= timeout:
                try:
                    sta.disconnect()
                except OSError:
                    pass
                raise OSError("Wi-Fi connection timed out")
            time.sleep_ms(100)

    def status(self):
        return self._driver().isconnected()

    def info(self):
        return str(self._driver().ifconfig())


wifi = WiFi()
oled = OLED()
mqttclient = MqttClient()


class dht:
    def __init__(self, pin):
        import dht
        from machine import Pin
        self._sensor = dht.DHT11(Pin(_gpio(pin)))

    def read(self):
        self._sensor.measure()
        return self._sensor.temperature(), self._sensor.humidity()


class ds18b20:
    def __init__(self, pin):
        from machine import Pin
        from onewire import OneWire
        from ds18x20 import DS18X20
        self._driver = DS18X20(OneWire(Pin(_gpio(pin))))

    def read(self):
        import time
        devices = self._driver.scan()
        if not devices:
            raise OSError("no 1-Wire thermometer")
        self._driver.convert_temp()
        time.sleep_ms(750)
        return self._driver.read_temp(devices[0])


class rgb:
    def __init__(self, pin, count=10):
        from machine import Pin
        from neopixel import NeoPixel
        self._strip = NeoPixel(Pin(_gpio(pin), Pin.OUT), count)

    def write(self, index=(0, 1, 2), r=0, g=0, b=0):
        if isinstance(index, int):
            index = (index,)
        for pos in index:
            self._strip[pos] = (r, g, b)
        self._strip.write()

    def clear(self):
        self._strip.fill((0, 0, 0))
        self._strip.write()


class tsd:
    def __init__(self, pin):
        self._pin = Pin(_gpio(pin), Pin.IN)

    def read(self):
        return self._pin.value()


class rfid:
    def __init__(self, sda=None, scl=None, *, i2c=None, address=None):
        if not _shared_i2c(sda, scl):
            raise ValueError("pass i2c=machine.I2C(...) for an external reader")
        from mfrc import Scan_Rfid
        self._scanner = Scan_Rfid(i2c, address)

    def deinit(self):
        self._scanner.deinit()

    def scanning(self, wait=True):
        import time
        start = time.ticks_ms()
        while True:
            card = self._scanner.scanning()
            if card or not wait:
                return card
            if wait is not True and time.ticks_diff(time.ticks_ms(), start) >= wait * 1000:
                return None
            time.sleep_ms(100)


class force:
    def __init__(self, sda=None, scl=None):
        if not _shared_i2c(sda, scl):
            raise ValueError("expected I2C0")
        from delvebit import DelveBit
        self.dev = DelveBit(0x6f, board.i2c())
        self._offset = 0

    def zero(self):
        self._offset = self.dev.common_measure()

    def read(self, mass=True):
        value = self.dev.common_measure() - self._offset
        return round(value * 1000 / 9.80665 if mass else value, 2)


class speaker:
    def __init__(self, pin):
        self._output = PWM(Pin(_gpio(pin)), freq=1000, duty=0)

    def tone(self, freq=1000, dur=None):
        import time
        self._output.freq(freq)
        self._output.duty(512)
        if dur is not None:
            try:
                time.sleep_ms(dur)
            finally:
                self.stop()

    def stop(self):
        self._output.duty(0)

    def deinit(self):
        self._output.deinit()


def get_dict_from_str(s):
    return dict(line.split(None, 1) for line in s.split("\n") if line.strip())


def get_dict_from_file(dict_file):
    with open(dict_file) as stream:
        return get_dict_from_str(stream.read())
