# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Check the Z20 wiring across MicroPython and Board Manager."""
import csv
from pathlib import Path
import re
import runpy
import unittest

try:
    import yaml
except ImportError:
    yaml = None

ROOT = Path(__file__).resolve().parents[2]
BOARD = ROOT / "boards/LABPLUS_Z20"
PORT = BOARD / "port"


class Z20BoardTests(unittest.TestCase):
    def test_flash_layout_and_psram(self):
        defaults = (PORT / "sdkconfig.board").read_text()
        self.assertIn("CONFIG_ESPTOOLPY_FLASHSIZE_16MB=y", defaults)
        table = re.search(r'CONFIG_PARTITION_TABLE_CUSTOM_FILENAME="([^"]+)"', defaults)[1]
        with (PORT / Path(table).name).open() as source:
            rows = csv.reader(source, skipinitialspace=True)
            parts = {r[0]: (int(r[3], 0), int(r[4], 0)) for r in rows if r and not r[0].startswith("#")}
        app, capacity = parts["factory"]
        fat, size = parts["ffat"]
        self.assertEqual((app, capacity), (0x10000, 0x693000))
        self.assertEqual((fat, size), (0x6A3000, 0x95D000))
        self.assertEqual(app + capacity, fat)
        self.assertEqual(fat + size, 16 * 1024 * 1024)
        memory = (PORT / "sdkconfig.s3_z20").read_text()
        self.assertIn("CONFIG_SPIRAM_MODE_OCT=y", memory)
        self.assertIn("CONFIG_SPIRAM_TYPE_ESPPSRAM64=y", memory)

    def test_sd_slot_is_disabled_and_reports_no_card(self):
        header = (PORT / "mpconfigboard.h").read_text()
        self.assertRegex(header, r"#define\s+MICROPY_HW_ENABLE_SDCARD\s+\(0\)")
        presence = (BOARD / "sdcard.c").read_text()
        self.assertRegex(presence, r"bool esp_vision_board_sdcard_is_present\(void\)\s*\{\s*return false;\s*\}")

    @unittest.skipUnless(yaml, "PyYAML required for Board Manager configuration")
    def test_shared_i2c_audio_and_display(self):
        def records(key):
            data = yaml.safe_load((BOARD / "bmgr" / f"board_{key}.yaml").read_text())
            return {item["name"]: item for item in data[key]}

        devices = records("devices")
        ports = records("peripherals")
        header = (PORT / "mpconfigboard.h").read_text()
        defines = {key: int(value) for key, value in re.findall(r"#define (\w+) \((\d+)\)", header)}
        self.assertEqual(defines["ESP_VISION_SHARED_BOARD_I2C0"], 1)
        self.assertEqual(defines["MICROPY_HW_ENABLE_UART_REPL"], 0)
        self.assertEqual(defines["MICROPY_HW_USB_UVC"], 0)
        buses = [p["config"] for p in ports.values() if p["type"] == "i2c"]
        self.assertEqual(buses, [{"port": 0, "pins": {"scl": 43, "sda": 44}}])
        for pin, gpio in buses[0]["pins"].items():
            self.assertEqual(defines["MICROPY_HW_I2C0_" + pin.upper()], gpio)
        self.assertEqual(defines["ESP_VISION_BOARD_I2C0_FREQ_HZ"], 100000)
        self.assertEqual(set(devices), {"audio_dac", "audio_adc", "lcd_brightness", "display_lcd"})
        panel = devices["display_lcd"]["config"]
        spi = ports["spi_display"]["config"]["spi_bus_config"]
        self.assertEqual((panel["x_max"], panel["y_max"]), (320, 240))
        self.assertEqual(panel["io_spi_config"]["trans_queue_depth"], 1)
        self.assertGreater(spi["max_transfer_sz"], 0)
        self.assertLessEqual(spi["max_transfer_sz"], 4092)
        self.assertEqual(devices["audio_adc"]["config"]["adc_init_gain"], 24)
        for name in ("audio_dac", "audio_adc"):
            codec = devices[name]
            self.assertEqual(codec["chip"], "es8311")
            sound, control = codec["peripherals"]
            self.assertEqual(control, {"name": "i2c_master", "address": 0x19 << 1,
                                       "frequency": defines["ESP_VISION_BOARD_I2C0_FREQ_HZ"]})
            self.assertEqual(ports[sound["name"]]["config"]["pins"],
                             {"mclk": 38, "dout": 39, "din": 40, "bclk": 41, "ws": 42})
        backlight = ports["ledc_backlight"]["config"]
        self.assertEqual(backlight["gpio_num"], 13)
        self.assertGreaterEqual(backlight["channel"], defines["MICROPY_HW_PWM_CHANNELS"])
        self.assertGreaterEqual(backlight["timer_sel"], defines["MICROPY_HW_PWM_TIMERS"])

    def test_first_boot_does_not_require_external_devices(self):
        main = runpy.run_path(str(BOARD / "board_inisetup.py"))["MAIN_PY"]
        self.assertNotIn("sensor", main)
        compile(main, "main.py", "exec")
