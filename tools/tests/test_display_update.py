# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Exercise the direct display driver against asynchronous SPI and synchronous RGB panels."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

TESTS = Path(__file__).resolve().parent


class DisplayUpdateTests(unittest.TestCase):
    def test_region_transfers_and_capture(self):
        compiler = shutil.which("cc")
        if not compiler:
            self.skipTest("native C compiler unavailable")
        with tempfile.TemporaryDirectory(prefix="display-update-") as directory:
            path = Path(directory)
            # The harness supplies these interfaces before including all of display.c.
            for header in ("esp_idf_version.h", "esp_lcd_panel_io.h", "esp_lcd_panel_ops.h",
                           "esp_lcd_panel_rgb.h", "imlib.h"):
                (path / header).touch()
            for rgb, version in ((0, 60100), (1, 60100), (1, 50500)):
                with self.subTest(rgb=rgb, version=version):
                    executable = path / "display-update"
                    subprocess.run([
                        compiler, "-std=c11", "-Wall", "-Wextra", "-Werror",
                        f"-DESP_VISION_LCD_SINGLE_RGB565_FB={rgb}", f"-DESP_IDF_VERSION={version}",
                        f"-I{path}", f"-I{TESTS / 'ev_mux_tx_stubs'}",
                        str(TESTS / "display_update_host_test.c"), "-o", str(executable),
                    ], check=True)
                    subprocess.run([str(executable)], check=True)
