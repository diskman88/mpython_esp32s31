# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import pathlib
import itertools
import re
import shutil
import subprocess
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[2]


class EvMuxTxFaultInjectionTest(unittest.TestCase):
    def test_native_scheduler_faults(self):
        compiler = shutil.which("cc") or shutil.which("gcc")
        if compiler is None:
            self.skipTest("a native C compiler is unavailable")

        source = ROOT / "tools/tests/test_ev_mux_tx_faults.c"
        stubs = ROOT / "tools/tests/ev_mux_tx_stubs"
        for spiram_enabled, iris_enabled in itertools.product((False, True), repeat=2):
            with self.subTest(config_spiram=spiram_enabled, iris=iris_enabled):
                with tempfile.TemporaryDirectory(prefix="ev-mux-tx-") as temp_dir:
                    binary = pathlib.Path(temp_dir) / "test_ev_mux_tx_faults"
                    subprocess.run(
                        [
                            compiler,
                            "-std=gnu11",
                            "-Wall",
                            "-Werror",
                            "-Wno-unused-function",
                            "-Wno-unused-variable",
                            f"-DCONFIG_SPIRAM={int(spiram_enabled)}",
                            f"-DESP_VISION_ENABLE_IRISFW={int(iris_enabled)}",
                            f"-I{stubs}",
                            f"-I{ROOT / 'platform'}",
                            str(source),
                            "-o",
                            str(binary),
                        ],
                        check=True,
                        cwd=ROOT,
                    )
                    subprocess.run([str(binary)], check=True, cwd=ROOT)

    def test_mphalport_raw_output_is_explicitly_board_opt_in(self):
        source = (ROOT / "overlay/micropython/ports/esp32/mphalport.c").read_text()
        start = source.index("mp_uint_t mp_hal_stdout_tx_strn")
        end = source.index("mp_uint_t mp_hal_ticks_ms", start)
        function = source[start:end]
        mux_guard = re.search(
            r"if\s*\(ev_stdio_mux_enabled\(\)\)\s*\{(.*?)\n\s*\}",
            function, re.DOTALL,
        )
        self.assertIsNotNone(mux_guard)
        self.assertIn("ev_stdio_write_repl_stdout(str, len)", mux_guard.group(1))
        self.assertIn("#if ESP_VISION_USJ_RAW_REPL", mux_guard.group(1))
        self.assertIn("session.has_owner", mux_guard.group(1))
        self.assertIn("return ev_stdio_write_repl_stdout(str, len) ? len : 0;", function)
        self.assertLess(mux_guard.end(), function.index("uart_stdout_tx_strn"))
        self.assertLess(mux_guard.end(), function.index("mp_usbd_cdc_tx_strn"))


if __name__ == "__main__":
    unittest.main()
