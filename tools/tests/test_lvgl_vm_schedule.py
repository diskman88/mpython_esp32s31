# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Exercise the LVGL VM dispatcher's queue and generation handling."""

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class LvglVmScheduleTests(unittest.TestCase):
    def test_queue_coalescing_failure_and_stale_work(self):
        compiler = shutil.which('cc')
        if not compiler:
            self.skipTest('native C compiler unavailable')
        source = (ROOT / 'modules/py_lvgl_port.c').read_text()
        dispatch = source[source.index('static mp_obj_t py_lvgl_tick('):
                          source.index('\n#if ESP_VISION_ENABLE_LCD_TOUCH\nstatic void py_lvgl_touch_read(')]
        prelude = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
typedef intptr_t mp_obj_t;
typedef int esp_err_t;
typedef struct { void *ret_val; } nlr_buf_t;
#define nlr_push(n) (0)
#define nlr_pop() ((void)0)
static void nlr_jump(void *value) { (void)value; assert(false); }
#define ESP_OK 0
#define MP_OBJ_SMALL_INT_VALUE(n) (n)
#define MP_OBJ_NEW_SMALL_INT(n) (n)
#define MP_OBJ_FROM_PTR(n) ((mp_obj_t)(intptr_t)(n))
#define MP_DEFINE_CONST_FUN_OBJ_1(name, fn) int name
#define mp_const_none 0
#define portENTER_CRITICAL(x) ((void)(x))
#define portEXIT_CRITICAL(x) ((void)(x))
static int s_lock, calls, queued, allow_queue=1;
static esp_err_t s_touch_error, s_display_error;
static void py_lvgl_raise(esp_err_t err) { assert(err == ESP_OK); }
static bool s_running, s_pending, s_in_handler;
static unsigned s_generation;
static mp_obj_t queued_arg;
static void lv_timer_handler(void) { calls++; }
static bool mp_sched_schedule(mp_obj_t fn, mp_obj_t arg) {
    (void)fn; if(!allow_queue) return false; queued++; queued_arg=arg; return true;
}
'''
        main = r'''
int main(void) {
    esp_vision_lvgl_schedule(); assert(!queued);
    s_running=true; s_generation=1;
    esp_vision_lvgl_schedule(); esp_vision_lvgl_schedule();
    assert(queued==1 && s_pending);
    py_lvgl_tick(queued_arg); assert(calls==1 && !s_pending);
    allow_queue=0; esp_vision_lvgl_schedule(); assert(!s_pending);
    allow_queue=1; esp_vision_lvgl_schedule(); assert(s_pending && queued==2);
    s_generation=2; s_pending=false; esp_vision_lvgl_schedule();
    assert(s_pending && queued==3);
    py_lvgl_tick(1); assert(calls==1 && s_pending);
    py_lvgl_tick(2); assert(calls==2 && !s_pending);
    s_running=false; py_lvgl_tick(2); assert(calls==2);
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path / 'schedule.c').write_text(prelude + dispatch + main)
            subprocess.run([compiler, '-std=c11', '-Wall', '-Wextra', '-Werror', str(path / 'schedule.c'),
                            '-o', str(path / 'schedule')], check=True, capture_output=True, text=True)
            subprocess.run([str(path / 'schedule')], check=True, capture_output=True)


if __name__ == '__main__':
    unittest.main()
