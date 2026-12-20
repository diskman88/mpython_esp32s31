from machine import I2C, SoftI2C


class STM8:
    def __init__(self, i2c: I2C | SoftI2C, address: int = 0x11) -> None: ...
    def battery_mv(self) -> int:
        """Return the unmodified battery voltage reported by the controller in millivolts."""
        ...
    def set_motor(self, motor: int, speed: int) -> None:
        """Set motor 1 or 2 to a signed speed from -100 to 100; zero stops it."""
        ...
    def power_off(self) -> None:
        """Request power-off from the controller."""
        ...
    def deinit(self) -> None:
        """Stop motors controlled by this instance."""
        ...
