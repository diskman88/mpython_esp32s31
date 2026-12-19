# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Exercise native touch ownership and failed-release recovery."""

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class TouchLeaseTests(unittest.TestCase):
    def test_exclusive_lease_and_retry(self):
        compiler = shutil.which('cc')
        if not compiler:
            self.skipTest('native C compiler unavailable')
        source = (ROOT / 'platform/lcd_touch.c').read_text()
        body = source[source.index('static const char *TAG'):source.index('\n#else\n')]
        prelude = r'''
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
typedef int esp_err_t;
typedef void *esp_lcd_touch_handle_t;
typedef struct { esp_lcd_touch_handle_t touch_handle; } dev_lcd_touch_handles_t;
typedef struct { uint16_t x,y; } esp_lcd_touch_point_data_t;
typedef struct { uint16_t x,y; } esp_vision_lcd_touch_point_t;
#define ESP_VISION_LCD_TOUCH_MAX_POINTS 5
#define ESP_OK 0
#define ESP_FAIL 1
#define ESP_ERR_INVALID_ARG 2
#define ESP_ERR_INVALID_STATE 3
#define ESP_ERR_NOT_SUPPORTED 4
#define ESP_LOGW(tag, ...) ((void)(tag))
static int initialized, deinitializations, fail_close;
static bool esp_board_manager_check_name(const char *name) { (void)name; return true; }
static int esp_board_manager_init_device_by_name(const char *name) { (void)name; initialized++; return 0; }
static int esp_board_manager_deinit_device_by_name(const char *name) {
    (void)name; deinitializations++; return fail_close ? 1 : 0;
}
static int esp_board_manager_get_device_handle(const char *name,void **out) {
    static dev_lcd_touch_handles_t handles={(void *)1}; (void)name; *out=&handles; return 0;
}
static int esp_lcd_touch_read_data(void *h) { (void)h; return 0; }
static int esp_lcd_touch_get_data(void *h,esp_lcd_touch_point_data_t *p,uint8_t *n,int max) {
    (void)h; (void)p; (void)max; *n=0; return 0;
}
void esp_vision_lcd_touch_deinit(void);
'''
        main = r'''
int main(void) {
    assert(!esp_vision_lcd_touch_in_use());
    assert(esp_vision_lcd_touch_init()==0);
    assert(esp_vision_lcd_touch_in_use());
    assert(esp_vision_lcd_touch_acquire()==ESP_ERR_INVALID_STATE);
    esp_vision_lcd_touch_deinit();
    assert(esp_vision_lcd_touch_acquire()==0);
    assert(esp_vision_lcd_touch_init()==ESP_ERR_INVALID_STATE);
    fail_close=1;
    assert(esp_vision_lcd_touch_release()==ESP_FAIL);
    assert(s_leased && s_initialized && s_lcd_touch==NULL);
    assert(esp_vision_lcd_touch_in_use());
    fail_close=0;
    assert(esp_vision_lcd_touch_release()==0);
    assert(!s_leased && !s_initialized && deinitializations==3);
    assert(!esp_vision_lcd_touch_in_use());
    assert(esp_vision_lcd_touch_acquire()==0 && initialized==3);
    assert(esp_vision_lcd_touch_release()==0);
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path / 'touch.c').write_text(prelude + body + main)
            subprocess.run([compiler, '-std=c11', '-Wall', '-Wextra', '-Werror', str(path / 'touch.c'),
                            '-o', str(path / 'touch')], check=True, capture_output=True, text=True)
            subprocess.run([str(path / 'touch')], check=True, capture_output=True)


if __name__ == '__main__':
    unittest.main()
