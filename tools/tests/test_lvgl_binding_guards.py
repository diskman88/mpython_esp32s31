# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('lvgl_guards', ROOT / 'tools/prepare_lvgl_bindings.py')
guards = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(guards)


class BindingGuardTests(unittest.TestCase):
    def test_filter_preprocessed_headers(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'binding test'
            folder.mkdir()
            pp = folder / 'lvgl.pp'
            pp.write_text('# 1 "lvgl.h"\npublic_a\n# 2 "src/internal.h"\nprivate\n# 3 "lvgl.h"\npublic_b\n')
            generator = folder / 'generator.py'
            generator.write_text("import sys\nprint(open(sys.argv[sys.argv.index('-E') + 1]).read())\n")
            output = folder / 'output.c'
            guards.generate(str(generator), str(pp), 'config.h', 'lvgl.h', str(output), 'internal.h')
            result = output.read_text()
            self.assertIn('public_a', result)
            self.assertNotIn('private', result)
            self.assertIn('public_b', result)

    def fixture(self):
        source = '''#define LV_OBJ_T lv_obj_t
        lv_deinit();
mp_lv_obj_style_init, lv_deinit);
mp_funcptr_lv_display_flush_wait_cb_t, lv_display_delete);
mp_lv_indev_delete, lv_indev_delete);
static MP_DEFINE_CONST_LV_FUN_OBJ_STATIC_VAR(mp_mp_lv_deinit_gc_mpobj, 0, mp_mp_lv_init_gc, mp_lv_deinit_gc);
    { MP_ROM_QSTR(MP_QSTR_mp_lv_deinit_gc), MP_ROM_PTR(&mp_mp_lv_deinit_gc_mpobj) },
'''
        for index in range(20):
            result = 'void' if index % 2 == 0 else 'int'
            ret = 'return;' if result == 'void' else 'return 1;'
            source += 'GENMPY_UNUSED static {} cb{}_callback(void *arg)\n{{\n    {}\n}}\n'.format(result, index, ret)
        return source

    def test_lifecycle_and_callback_guards(self):
        result = guards.prepare(self.fixture())
        self.assertIn('mp_lv_obj_style_init, esp_vision_lvgl_core_deinit);', result)
        self.assertIn('mp_funcptr_lv_display_flush_wait_cb_t, esp_vision_lvgl_display_delete);', result)
        self.assertIn('mp_lv_indev_delete, esp_vision_lvgl_indev_delete);', result)
        self.assertNotIn('MP_ROM_QSTR(MP_QSTR_mp_lv_deinit_gc)', result)
        self.assertEqual(result.count('if (esp_vision_lvgl_callbacks_suppressed())'), 20)
        self.assertEqual(result.count('nlr_pop();'), 20)
        self.assertEqual(result.count('mp_obj_print_exception('), 20)
        self.assertIn('if (esp_vision_lvgl_callbacks_suppressed()) { return (int){0}; }', result)

    def test_rejects_unexpected_generated_output(self):
        with self.assertRaises(ValueError):
            guards.prepare(self.fixture().replace('mp_lv_indev_delete, lv_indev_delete);', 'changed'))


if __name__ == '__main__':
    unittest.main()
