# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Check the pinned port adaptation and reject a changed upstream source."""

import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('lvgl_port_prepare', ROOT / 'tools/prepare_lvgl_port.py')
prepare = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prepare)


class LvglPortPreparationTests(unittest.TestCase):
    def test_vm_dispatch_and_join_before_cleanup(self):
        source = (ROOT / 'tools/tests/fixtures/lvgl_port/upstream.c').read_text()
        adapted = prepare.prepare(source)
        self.assertNotIn('lv_timer_handler();', adapted)
        self.assertNotIn('lv_init();', adapted)
        self.assertNotIn('lv_deinit();', adapted)
        self.assertIn('esp_vision_lvgl_schedule();', adapted)
        self.assertIn('xSemaphoreTake(s_vm_port_done, pdMS_TO_TICKS(5000))', adapted)
        self.assertLess(adapted.index('lvgl_port_task_deinit();\n    xSemaphoreGive(s_vm_port_done);'),
                        adapted.index('vTaskDeleteWithCaps(NULL);'))

    def test_rejects_modified_source(self):
        source = (ROOT / 'tools/tests/fixtures/lvgl_port/upstream.c').read_text()
        with self.assertRaises(ValueError):
            prepare.prepare(source + '\n')


if __name__ == '__main__':
    unittest.main()
