# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Fault-inject the adapted upstream display allocation path."""

import importlib.util
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('lvgl_display_prepare', ROOT / 'tools/prepare_lvgl_display.py')
prepare = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prepare)
FIXTURE = ROOT / 'tools/tests/fixtures/lvgl_port/upstream_display.c'


class LvglDisplayPreparationTests(unittest.TestCase):
    def test_rejects_modified_upstream(self):
        with self.assertRaises(ValueError):
            prepare.prepare(FIXTURE.read_text() + '\n')

    def test_allocation_and_vm_exception_rollback(self):
        compiler = shutil.which('cc')
        if not compiler:
            self.skipTest('native C compiler unavailable')
        source = prepare.prepare(FIXTURE.read_text())
        start = source.index('static lv_display_t *lvgl_port_add_disp_priv(', source.index('void lvgl_port_flush_ready('))
        body = source[start:source.index('\n#if LVGL_PORT_HANDLE_FLUSH_READY', start)]
        prelude = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <setjmp.h>
typedef int esp_err_t;
typedef int lv_color_t;
typedef int lv_color_format_t;
typedef void *SemaphoreHandle_t;
typedef struct lv_display_t { void *driver; } lv_display_t;
typedef struct {
    void *io_handle,*panel_handle,*control_handle;
    unsigned buffer_size,hres,vres; bool double_buffer,monochrome;
    struct { bool swap_xy,mirror_x,mirror_y; } rotation;
    void *rounder_cb; int color_format;
    struct { bool buff_dma,buff_spiram,swap_bytes,sw_rotate,direct_mode,full_refresh; } flags;
} lvgl_port_display_cfg_t;
typedef struct { int disp_type; bool avoid_tearing; } lvgl_port_disp_priv_cfg_t;
typedef struct {
    void *io_handle,*panel_handle,*control_handle,*rounder_cb,*draw_buffs[3],*oled_buffer;
    struct { bool swap_xy,mirror_x,mirror_y; } rotation;
    struct { bool swap_bytes,sw_rotate,monochrome,direct_mode,full_refresh; } flags;
    int current_rotation; void *trans_sem; lv_display_t *disp_drv;
} lvgl_port_display_ctx_t;
typedef struct { jmp_buf state; } nlr_buf_t;
static nlr_buf_t *active_nlr;
#define nlr_push(n) (active_nlr=(n),setjmp((n)->state))
#define nlr_pop() (active_nlr=NULL)
#define raise_nlr() do { nlr_buf_t *saved=active_nlr; active_nlr=NULL; longjmp(saved->state,1); } while(0)
#define ESP_OK 0
#define ESP_ERR_NO_MEM 1
#define ESP_ERR_NOT_SUPPORTED 2
#define ESP_ERR_INVALID_ARG 3
#define ESP_GOTO_ON_FALSE(c,e,l,...) do { if(!(c)) { ret=(e); goto l; } } while(0)
#define ESP_RETURN_ON_FALSE(c,v,...) do { if(!(c)) return (v); } while(0)
#define ESP_GOTO_ON_ERROR(c,l,...) do { ret=(c); if(ret) goto l; } while(0)
#define SOC_PSRAM_DMA_CAPABLE 1
#define SOC_LCDCAM_RGB_LCD_SUPPORTED 0
#define SOC_MIPI_DSI_SUPPORTED 0
#define ESP_IDF_VERSION 0
#define ESP_IDF_VERSION_VAL(a,b,c) 0
#define CONFIG_LCD_RGB_ISR_IRAM_SAFE 0
#define CONFIG_LV_COLOR_DEPTH_1 0
#define CONFIG_LV_DRAW_BUF_ALIGN 4
#define LVGL_PORT_PPA 0
#define LVGL_PORT_DISP_TYPE_RGB 1
#define LVGL_PORT_DISP_TYPE_DSI 2
#define LV_COLOR_FORMAT_RGB565 1
#define LV_COLOR_FORMAT_RGB888 2
#define LV_COLOR_FORMAT_XRGB8888 3
#define LV_COLOR_FORMAT_ARGB8888 4
#define LV_COLOR_FORMAT_I1 5
#define LVGL_PORT_IS_RGB565(c) ((c)==LV_COLOR_FORMAT_RGB565)
#define LV_DISPLAY_ROTATION_0 0
#define LV_DISPLAY_RENDER_MODE_FULL 1
#define LV_DISPLAY_RENDER_MODE_DIRECT 2
#define LV_DISPLAY_RENDER_MODE_PARTIAL 3
#define LV_EVENT_RESOLUTION_CHANGED 1
#define LV_EVENT_INVALIDATE_AREA 2
#define LV_EVENT_REFR_REQUEST 3
#define MALLOC_CAP_DMA 1
#define MALLOC_CAP_SPIRAM 2
#define MALLOC_CAP_DEFAULT 4
static int alloc_attempt, fail_alloc, live_allocs, fail_stage, deleted;
static lv_display_t partial,*head;
static void *test_malloc(size_t n) { alloc_attempt++; if(alloc_attempt==fail_alloc) return NULL; void *p=malloc(n); if(p)live_allocs++; return p; }
static void test_free(void *p) { if(p) { live_allocs--; free(p); } }
#define malloc test_malloc
#define free test_free
static void *heap_caps_aligned_alloc(unsigned a,size_t n,unsigned caps) { (void)a;(void)caps;return test_malloc(n); }
static void *heap_caps_malloc(size_t n,unsigned caps) { (void)caps;return test_malloc(n); }
static int lv_color_format_get_size(int fmt) { (void)fmt; return 2; }
static void *xSemaphoreCreateCounting(int n,int initial) { (void)n;(void)initial;return test_malloc(1); }
static void vSemaphoreDelete(void *sem) { test_free(sem); }
static lv_display_t *lv_display_get_next(lv_display_t *d) { (void)d; return head; }
static void lv_display_delete(lv_display_t *d) { assert(d==head); head=NULL; deleted++; }
static lv_display_t *lv_display_create(unsigned w,unsigned h) {
    (void)w;(void)h; if(fail_stage==1) raise_nlr();
    head=&partial; if(fail_stage==2) raise_nlr(); return head;
}
static void lv_display_set_color_format(lv_display_t *d,int f) { (void)d;(void)f; }
static void lv_display_set_buffers(lv_display_t *d,void *a,void *b,unsigned n,int mode) { (void)d;(void)a;(void)b;(void)n;(void)mode; }
static void lvgl_port_flush_callback(void) {}
static void lvgl_port_disp_size_update_callback(void) {}
static void lvgl_port_display_invalidate_callback(void) {}
static void lv_display_set_flush_cb(lv_display_t *d,void (*cb)(void)) { (void)d;(void)cb; }
static void lv_display_add_event_cb(lv_display_t *d,void (*cb)(void),int e,void *p) {
    (void)d;(void)cb;(void)e;(void)p; if(fail_stage==3) raise_nlr();
}
static void lv_display_set_driver_data(lv_display_t *d,void *p) { d->driver=p; }
'''
        main = r'''
static void run(int fail_at,int stage,bool double_buffer,int expected_deleted) {
    lvgl_port_display_cfg_t cfg={.panel_handle=(void *)1,.buffer_size=20,.hres=10,.vres=2,
        .double_buffer=double_buffer,.color_format=LV_COLOR_FORMAT_RGB565};
    alloc_attempt=0; fail_alloc=fail_at; fail_stage=stage; deleted=0; head=NULL;
    assert(lvgl_port_add_disp_priv(&cfg,NULL)==NULL);
    assert(live_allocs==0 && head==NULL && deleted==expected_deleted && active_nlr==NULL);
}
int main(void) {
    run(1,0,false,0); run(2,0,false,0); run(3,0,true,0);
    run(0,1,false,0); run(0,2,false,1); run(0,3,false,1);
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path / 'display.c').write_text(prelude + body + main)
            result = subprocess.run([compiler, '-std=c11', '-Wall', '-Wextra', '-Werror',
                                     str(path / 'display.c'), '-o', str(path / 'display')],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            result = subprocess.run([str(path / 'display')], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
