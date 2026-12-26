# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Bus-level checks for the shared Python drivers, without moving hardware."""
import importlib.util
from pathlib import Path
import struct
import time
import unittest
from unittest.mock import patch

DRIVERS = Path(__file__).resolve().parents[2] / "modules/labplus"


def load(name):
    spec = importlib.util.spec_from_file_location(name, DRIVERS / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Bus:
    def __init__(self, registers=None):
        self.regs = registers or {}
        self.commands = []
        self.fail = None

    def readfrom_mem(self, addr, reg, n):
        data = self.regs[addr, reg]
        if isinstance(data, list):
            data = data.pop(0)
        assert len(data) == n
        return data

    def writeto_mem(self, addr, reg, data):
        self.regs[addr, reg] = data

    def writeto(self, addr, data):
        self.commands.append((addr, data))
        if data == self.fail:
            raise OSError("NACK")
        return len(data)

    def readfrom(self, addr, n):
        assert self.commands[-1] == (addr, b"\x03") and n == 2
        return b"\x21\x10"


class PythonDriverTests(unittest.TestCase):
    def test_sc7u22_ranges_discard_previous_sample(self):
        bus = Bus({(0x18, 1): bytes([0x6a]), (0x18, 4): bytes(1)})
        sensor = load("sc7u22").SC7U22(bus)
        for gyro, ranges in ((False, (2, 4, 8, 16)), (True, (2000, 1000, 500, 250, 125))):
            for code, scale in enumerate(ranges):
                sensor.set_range(gyro, scale)
                self.assertEqual(bus.regs[0x18, 0x43 if gyro else 0x41], bytes([code]))
                self.assertEqual(bus.regs[0x18, 0x7d], bytes([6]))
                bus.regs[0x18, 12] = [bytes(12), struct.pack(">hhhhhh", 16384, 0, 0, -16384, 0, 0)]
                values = sensor.read()
                self.assertAlmostEqual(values[3 if gyro else 0], scale * (-0.5 if gyro else 9.807 / 2))
        with self.assertRaises(ValueError):
            sensor.set_range(True, 16)
        sensor.deinit()
        self.assertEqual(bus.regs[0x18, 0x7d], bytes(1))

    def setUp(self):
        sleep = patch.object(time, "sleep_ms", create=True)
        self.wait = sleep.start()
        self.addCleanup(sleep.stop)

    def test_imu_burst_waits_for_both_axes_and_changes_scale(self):
        bus = Bus({(0x6a, 0): b"\x05", (0x6a, 0x2e): [b"\x01", b"\x03", b"\x03"],
                   (0x6a, 0x33): struct.pack("<hhhhhhh", -128, 4096, -4096, 0, 64, -64, 0)})
        imu = load("qmi8658").QMI8658(bus, 0x6a)
        self.assertEqual(imu.read(), (9.807, -9.807, 0, 1, -1, 0, -0.5))
        imu.configure(False, True, 3)
        imu.configure(True, True, 4)
        imu.configure(True, False, 6)
        self.assertEqual(bus.regs[0x6a, 4], b"\x46")
        self.assertEqual(imu.read(), (19.614, -19.614, 0, 0.5, -0.5, 0, -0.5))
        self.wait.assert_called_once_with(5)
        for args in ((False, True, 4), (True, True, 8), (False, False, 10), (True, False, 12)):
            with self.assertRaises(ValueError):
                imu.configure(*args)
        imu.deinit()
        self.assertEqual(bus.regs[0x6a, 8], b"\0")
        bus.regs[0x6a, 0x2e] = b"\0"
        with self.assertRaisesRegex(OSError, "timeout"):
            load("qmi8658").QMI8658(bus, 0x6a).read()

    def test_imu_version_uses_requested_address_and_clears_command(self):
        bus = Bus({(0x6a, 0): b"\x05", (0x6a, 0x2d): b"\x80", (0x6a, 0x49): b"ver"})
        imu = load("qmi8658").QMI8658(bus, 0x6a)
        self.assertEqual(imu.get_fw_version(), b"ver")
        self.assertEqual(bus.regs[0x6a, 0x0a], b"\0")
        bus.regs[0x6a, 0x2d] = b"\0"
        with self.assertRaisesRegex(OSError, "timed out"):
            imu.get_fw_version()
        self.assertEqual(bus.regs[0x6a, 0x0a], b"\0")

    def test_magnetometer_axis_low_nibbles_and_timeout(self):
        bus = Bus({(0x30, 0x39): b"\x10", (0x30, 0x18): b"\x40",
                   (0x30, 0): [b"\x00", bytes.fromhex("80007fff800a10f000")]})
        sensor = load("mmc5603").MMC5603(bus)
        self.assertEqual(sensor.read(), (0.00625, -0.00625, 1))
        bus.regs[0x30, 0x18] = b"\0"
        with self.assertRaisesRegex(OSError, "timeout"):
            sensor.read()

    def test_light_independent_gain_and_standby(self):
        cls = load("ltr308").LTR308
        a, b = (Bus({(0x53, 6): b"\xb1", (0x53, 13): b"\x1e\x00\xf0"}) for _ in range(2))
        first, second = cls(a), cls(b, gain=4)
        self.assertEqual(first.read(), (6, 30))
        self.assertEqual(second.read(), (1, 30))
        first.deinit()
        self.assertEqual(a.regs[0x53, 0], b"\0")
        self.assertEqual(b.regs[0x53, 0], b"\x02")
        with self.assertRaises(ValueError):
            cls(a, gain=-1)

    def test_barometer_signed_coefficients_and_samples(self):
        coeff = ((-20 & 4095) << 12 | 6).to_bytes(3, "big")
        coeff += (100000 << 20 | (-45 & 0xfffff)).to_bytes(5, "big")
        coeff += struct.pack(">hhhhh", -3, 9, 5, -2, 10)
        data = struct.pack(">i", -253952)[1:] + struct.pack(">i", 1572864)[1:]
        bus = Bus({(0x77, 13): b"\x10", (0x77, 8): b"\xc0",
                   (0x77, 16): coeff, (0x77, 0): data})
        barometer = load("spl06").SPL06(bus, 0x77)
        self.assertEqual(barometer.read(), (-4, 100026))
        self.wait.assert_called_once_with(260)
        barometer.deinit()
        self.assertEqual(bus.regs[0x77, 8], b"\0")

    def test_wrong_ids_do_not_write_registers(self):
        for name, address, reg in (("ltr308", 0x53, 6), ("qmi8658", 0x6b, 0),
                                   ("spl06", 0x76, 13), ("mmc5603", 0x30, 0x39)):
            bus = Bus({(address, reg): b"\xff"})
            with self.assertRaisesRegex(OSError, "ID mismatch"):
                getattr(load(name), name.upper())(bus)
            self.assertEqual(len(bus.regs), 1)

    def test_stm8_commands_and_stop_retry(self):
        mod = load("stm8")
        bus = Bus()
        controller = mod.STM8(bus)
        self.assertEqual(controller.battery_mv(), 4129)
        for args in ((0, 0), (3, 0), (1, 101), (2, -101)):
            with self.assertRaises(ValueError):
                controller.set_motor(*args)
        controller.set_motor(1, -100)
        controller.set_motor(2, 100)
        self.assertEqual(bus.commands[1:], [(17, b"\x01\x9c"), (17, b"\x02\x64")])
        bus.fail = b"\x01\x00"
        with self.assertRaises(OSError):
            mod._stop_all()
        self.assertEqual(bus.commands[-1], (17, b"\x02\x00"))
        bus.fail = None
        mod._stop_all()
        self.assertEqual(bus.commands[-1], (17, b"\x01\x00"))
        self.assertFalse(mod._active)
        controller.power_off()
        self.assertEqual(bus.commands[-1], (17, b"\x06\x01"))

    def test_failed_start_still_requires_stop(self):
        mod = load("stm8")
        bus = Bus()
        bus.fail = b"\x01\x32"
        with self.assertRaises(OSError):
            mod.STM8(bus).set_motor(1, 50)
        mod._stop_all()
        self.assertEqual(bus.commands[-1], (17, b"\x01\x00"))
