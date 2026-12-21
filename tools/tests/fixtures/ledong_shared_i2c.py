# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Run on a fresh Ledong Max VM; requires its MMC5603 sensor."""

import machine

try:
    machine.I2C(0, freq=400000)
except ValueError:
    pass
else:
    raise AssertionError("I2C0 accepted 400 kHz on first construction")

bus = machine.I2C(0)
assert "freq=100000," in repr(bus)
assert machine.I2C(0, freq=100000) is bus

from mpython import magnetometer

magnetometer.init()
try:
    assert machine.I2C(0) is bus
    addresses = bus.scan()
    assert 0x30 in addresses
    assert bus.readfrom_mem(0x30, 0x39, 1) == b"\x10"
    assert len(magnetometer.read()) == 3

    for kwargs in ({"scl": machine.Pin(23)}, {"freq": 400000}):
        try:
            machine.I2C(0, **kwargs)
        except ValueError:
            pass
        else:
            raise AssertionError("I2C0 reconfiguration was accepted")

    try:
        bus.writeto(0x30, b"", False)
    except OSError:
        pass
    else:
        raise AssertionError("I2C0 accepted stop=False")

    try:
        machine.I2C(1, scl=machine.Pin(24), sda=machine.Pin(9))
    except ValueError:
        pass
    else:
        raise AssertionError("another I2C controller accepted a board bus pin")

    if hasattr(machine, "I2CTarget"):
        try:
            machine.I2CTarget(0, addr=0x10)
        except ValueError:
            pass
        else:
            raise AssertionError("I2C0 target initialization was accepted")
finally:
    magnetometer.deinit()

assert bus.readfrom_mem(0x30, 0x39, 1) == b"\x10"
print("LEDONG_SHARED_I2C_OK", addresses)
