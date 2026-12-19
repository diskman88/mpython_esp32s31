#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Apply lifecycle guards to generated LVGL MicroPython bindings."""

import re
import subprocess
import sys
from pathlib import Path


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError('unexpected generated LVGL bindings')
    return source.replace(old, new, 1)


def prepare(source):
    source = replace_once(source, '#define LV_OBJ_T lv_obj_t', '''extern bool esp_vision_lvgl_callbacks_suppressed(void);
extern void esp_vision_lvgl_core_deinit(void);
extern void esp_vision_lvgl_display_delete(lv_display_t *display);
extern void esp_vision_lvgl_indev_delete(lv_indev_t *indev);
#define LV_OBJ_T lv_obj_t''')
    replacements = (
        ('mp_lv_obj_style_init, lv_deinit);', 'mp_lv_obj_style_init, esp_vision_lvgl_core_deinit);'),
        ('mp_funcptr_lv_display_flush_wait_cb_t, lv_display_delete);',
         'mp_funcptr_lv_display_flush_wait_cb_t, esp_vision_lvgl_display_delete);'),
        ('mp_lv_indev_delete, lv_indev_delete);', 'mp_lv_indev_delete, esp_vision_lvgl_indev_delete);'),
        ('        lv_deinit();\n', '        esp_vision_lvgl_core_deinit();\n'),
    )
    for old, new in replacements:
        source = replace_once(source, old, new)
    source = replace_once(source,
        '    { MP_ROM_QSTR(MP_QSTR_mp_lv_deinit_gc), MP_ROM_PTR(&mp_mp_lv_deinit_gc_mpobj) },\n', '')
    source = replace_once(source,
        'static MP_DEFINE_CONST_LV_FUN_OBJ_STATIC_VAR(mp_mp_lv_deinit_gc_mpobj, 0, mp_mp_lv_init_gc, mp_lv_deinit_gc);', '')

    pattern = re.compile(r'(GENMPY_UNUSED static ([^\n]+?) \w+_callback\([^\n]*\)\n\{\n)(.*?)(\n}\n)', re.DOTALL)

    def guard(match):
        result_type = match.group(2).strip()
        ret = 'return;' if result_type == 'void' else 'return ({}){{0}};'.format(result_type)
        body = match.group(3)
        returns = list(re.finditer(r'(?m)^    return(?: [^\n]*)?;', body))
        if len(returns) != 1:
            raise ValueError('unexpected generated LVGL callback body')
        pos = returns[0].start()
        body = body[:pos] + '    nlr_pop();\n' + body[pos:]
        return (match.group(1) + '    if (esp_vision_lvgl_callbacks_suppressed()) { ' + ret + ' }\n'
                '    int saved_nesting = _nesting;\n'
                '    nlr_buf_t callback_nlr;\n'
                '    if (nlr_push(&callback_nlr) != 0) {\n'
                '        _nesting = saved_nesting;\n'
                '        mp_obj_t exc = MP_OBJ_FROM_PTR(callback_nlr.ret_val);\n'
                '        if (mp_obj_is_subclass_fast(MP_OBJ_FROM_PTR(mp_obj_get_type(exc)), MP_OBJ_FROM_PTR(&mp_type_Exception))) {\n'
                '            mp_obj_print_exception(&mp_plat_print, exc);\n'
                '        } else {\n'
                '            mp_sched_exception(exc);\n'
                '        }\n'
                '        ' + ret + '\n'
                '    }\n' + body + match.group(4))

    source, count = pattern.subn(guard, source)
    if count < 20:
        raise ValueError('too few generated LVGL callbacks')
    return source


def generate(generator, preprocessed, config, header, output, *excluded):
    filtered = Path(preprocessed + '.filtered')
    keep = False
    with Path(preprocessed).open(encoding='utf-8') as source, filtered.open('w', encoding='utf-8') as target:
        for line in source:
            if line.startswith('# '):
                keep = not any(name in line for name in excluded)
            if keep:
                target.write(line)
    command = [sys.executable, generator, '-M', 'lvgl', '-MP', 'lv', f'-DLV_CONF_PATH="{config}"',
               '-MD', output + '.json', '-E', str(filtered), header]
    result = subprocess.run(command, stdout=subprocess.PIPE, check=True)
    Path(output).write_bytes(result.stdout)


if __name__ == '__main__':
    if sys.argv[1:2] == ['--generate']:
        generate(*sys.argv[2:])
        sys.exit(0)
    try:
        original, output = map(Path, sys.argv[1:])
        output.write_text(prepare(original.read_text(encoding='utf-8')), encoding='utf-8')
    except (OSError, ValueError) as error:
        sys.exit(str(error))
