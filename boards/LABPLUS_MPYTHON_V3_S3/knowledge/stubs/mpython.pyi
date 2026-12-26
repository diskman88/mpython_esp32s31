# SPDX-License-Identifier: Apache-2.0
from machine import I2C

PIN_MAP: dict[str, int]
BUZZER_PIN: int
IMU_INT_PIN: int

class _BoardI2C:
    scl: int
    sda: int
    def __call__(self) -> I2C: ...

class _Button:
    def value(self) -> int: ...
    def is_pressed(self) -> bool: ...
    def status(self) -> int: ...

class _Sensor:
    @property
    def initialized(self) -> bool: ...
    def init(self) -> None: ...
    def read(self) -> tuple: ...
    def deinit(self) -> None: ...

i2c: _BoardI2C
imu: _Sensor
magnetometer: _Sensor
button_a: _Button
button_b: _Button

def uuid() -> str: ...
def deinit() -> None: ...

class _Input:
    def read(self) -> int: ...

class _RGB:
    def __getitem__(self, index: int) -> tuple: ...
    def __setitem__(self, index: int, color: tuple) -> None: ...
    def fill(self, color: tuple) -> None: ...
    def write(self) -> None: ...

light: _Sensor
sound: _Input
rgb: _RGB
touchpad_p: _Input
touchpad_y: _Input
touchpad_t: _Input
touchpad_h: _Input
touchpad_o: _Input
touchpad_n: _Input
