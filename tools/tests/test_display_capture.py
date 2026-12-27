#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Compile production LCD-frame and RPC handlers; no second protocol client."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class DisplayCaptureTests(unittest.TestCase):
    def test_board_panel_release_retains_failed_resources_for_retry(self):
        compiler = shutil.which('cc')
        if not compiler:
            self.skipTest('native C compiler unavailable')
        source = (ROOT / 'platform/display.c').read_text()
        body = source[source.index('static esp_err_t esp_vision_board_display_release_panel('):
                      source.index('\nvoid esp_vision_board_display_deinit_panel(')]
        harness = r'''
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <string.h>
typedef int esp_err_t;
typedef void *esp_lcd_panel_io_handle_t;
typedef void *esp_lcd_panel_handle_t;
#define ESP_OK 0
#define CONFIG_ESP_BOARD_DEV_DISPLAY_LCD_SUPPORT 1
#define CONFIG_ESP_BOARD_DEV_LEDC_CTRL_SUPPORT 1
#define ESP_BOARD_DEVICE_NAME_LCD_BRIGHTNESS "backlight"
#define ESP_BOARD_DEVICE_NAME_DISPLAY_LCD "display"
static bool s_board_display_initialized=true, s_board_backlight_initialized=true;
static bool fail_light=true, fail_display=false;
static int panel_off, light_attempts, display_attempts;
static int esp_lcd_panel_disp_on_off(void *p,bool on) { assert(p==(void *)1 && !on); panel_off++; return 0; }
static void esp_vision_board_display_set_backlight(unsigned n) { assert(n==0); }
static int esp_board_manager_deinit_device_by_name(const char *name) {
    if(strcmp(name,"backlight")==0) { light_attempts++; return fail_light ? 9 : 0; }
    assert(strcmp(name,"display")==0); display_attempts++; return fail_display ? 8 : 0;
}
'''
        main = r'''
int main(void) {
    assert(esp_vision_board_display_release_panel(NULL,(void *)1)==9);
    assert(s_board_backlight_initialized && !s_board_display_initialized && panel_off==1);
    fail_light=false;
    assert(esp_vision_board_display_release_panel(NULL,(void *)1)==0);
    assert(!s_board_backlight_initialized && panel_off==1 && light_attempts==2 && display_attempts==1);
    s_board_display_initialized=true; fail_display=true;
    assert(esp_vision_board_display_release_panel(NULL,(void *)1)==8 && s_board_display_initialized);
    fail_display=false;
    assert(esp_vision_board_display_release_panel(NULL,(void *)1)==0 && !s_board_display_initialized);
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path / 'board-release.c').write_text(harness + body + main)
            subprocess.run([compiler, '-std=c11', '-Wall', '-Wextra', '-Werror', str(path / 'board-release.c'),
                            '-o', str(path / 'board-release')], check=True, capture_output=True, text=True)
            subprocess.run([str(path / 'board-release')], check=True, capture_output=True)

    def test_panel_lease_excludes_display_and_releases_on_failure(self):
        compiler = shutil.which('cc')
        if not compiler:
            self.skipTest('native C compiler unavailable')
        production = (ROOT / 'platform/display.c').read_text()
        header = (ROOT / 'platform/display.h').read_text()
        owner_type = header[header.index('typedef enum {\n    ESP_VISION_DISPLAY_OWNER_NONE'):
                            header.index('esp_vision_display_owner_t esp_vision_display_owner(void);')]
        lease = production[production.index('esp_err_t esp_vision_display_acquire_panel('):
                           production.index('\nbool esp_vision_display_is_ready(')]
        harness = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
#define ESP_ERR_NO_MEM 4
#define MALLOC_CAP_SPIRAM 1
#define MALLOC_CAP_8BIT 2
#include <stddef.h>
typedef int esp_err_t;
typedef void *esp_lcd_panel_io_handle_t;
typedef void *esp_lcd_panel_handle_t;
#define ESP_OK 0
#define ESP_ERR_INVALID_ARG 1
#define ESP_ERR_INVALID_STATE 2
#define ESP_ERR_NOT_SUPPORTED 3
#define ESP_VISION_LCD_WIDTH 480
#define ESP_VISION_LCD_HEIGHT 800
static struct { bool ready,panel_leased,boot_splash,frame_valid,panel_draw_failed;
                uint16_t *framebuffer; size_t framebuffer_size; unsigned width,height,backlight; void *io_handle,*panel_handle; } s_display;
#if ESP_VISION_LCD_LVGL_SPI
static uint16_t pixels[ESP_VISION_LCD_WIDTH * ESP_VISION_LCD_HEIGHT];
static bool out_of_memory;
static void *esp_vision_memory_aligned_alloc_caps(size_t alignment, size_t size, unsigned caps) {
    assert(alignment==16 && size==sizeof(pixels) && caps==(MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT));
    return out_of_memory ? NULL : pixels;
}
static void esp_vision_display_release_framebuffer(void) {
    s_display.framebuffer=NULL;
    s_display.framebuffer_size=0;
}
static int esp_vision_display_submit_frame(void) { return 17; }
#endif
static void esp_vision_display_deinit(void) {
    assert(s_display.boot_splash && s_display.ready);
    s_display.ready=false;
    s_display.boot_splash=false;
}
static int init_error, on_error, release_error, initialized, released, lit;
static int esp_vision_board_display_backlight_init(void) { return 0; }
static int esp_vision_board_display_init_panel(unsigned w,unsigned h,void **io,void **panel) {
    assert(w==480 && h==800); initialized++; if(init_error) return init_error;
    *io=(void *)1; *panel=(void *)2; return 0;
}
static int esp_vision_display_panel_disp_on_off(bool on) { assert(on); return on_error; }
static int esp_vision_board_display_release_panel(void *io,void *panel) {
    if(!io && !panel) return 0;
    assert(io==(void *)1 && panel==(void *)2); if(release_error) return release_error; released++; return 0;
}
static unsigned esp_vision_display_clamp_backlight(unsigned n) { return n>100?100:n; }
static void esp_vision_board_display_set_backlight(unsigned n) { lit=n; }
static int esp_vision_display_release_panel(void);
'''
        main = r'''
int main(void) {
    void *io=(void *)3,*panel=(void *)4;
    assert(esp_vision_display_owner()==ESP_VISION_DISPLAY_OWNER_NONE);
    assert(esp_vision_display_acquire_panel(100,NULL,&panel)==ESP_ERR_INVALID_ARG);
    s_display.ready=true;
    assert(esp_vision_display_acquire_panel(100,&io,&panel)==ESP_ERR_INVALID_STATE);
    assert(!io && !panel && !initialized);
    assert(esp_vision_display_owner()==ESP_VISION_DISPLAY_OWNER_DIRECT);
    s_display.ready=false; init_error=9;
    assert(esp_vision_display_acquire_panel(100,&io,&panel)==9 && !s_display.panel_leased);
    init_error=0; on_error=8;
    assert(esp_vision_display_acquire_panel(100,&io,&panel)==8 && released==1);
    assert(!s_display.io_handle && !s_display.panel_handle && !s_display.panel_leased);
    on_error=0;
    s_display.ready=s_display.boot_splash=s_display.frame_valid=s_display.panel_draw_failed=true;
    assert(esp_vision_display_owner()==ESP_VISION_DISPLAY_OWNER_NONE);
    assert(esp_vision_display_acquire_panel(120,&io,&panel)==0 && lit==100);
    assert(!s_display.boot_splash && !s_display.ready);
    assert(!s_display.frame_valid && !s_display.panel_draw_failed);
    assert(esp_vision_display_owner()==ESP_VISION_DISPLAY_OWNER_LVGL);
    assert(io==(void *)1 && panel==(void *)2 && s_display.panel_leased);
    assert(esp_vision_display_acquire_panel(100,&io,&panel)==ESP_ERR_INVALID_STATE);
#if ESP_VISION_LCD_LVGL_SPI
    uint16_t *canvas=NULL;
    out_of_memory=true;
    assert(esp_vision_display_alloc_canvas(&canvas)==ESP_ERR_NO_MEM && !canvas);
    assert(esp_vision_display_submit_canvas()==ESP_ERR_INVALID_STATE);
    out_of_memory=false;
    assert(esp_vision_display_alloc_canvas(&canvas)==0 && canvas==pixels);
    assert(esp_vision_display_alloc_canvas(&canvas)==ESP_ERR_INVALID_STATE);
    assert(esp_vision_display_submit_canvas()==17);
#endif
    s_display.frame_valid=true;
    release_error=7;
    assert(esp_vision_display_release_panel()==7 && s_display.panel_leased && released==1);
    assert(!s_display.frame_valid);
    assert(esp_vision_display_owner()==ESP_VISION_DISPLAY_OWNER_LVGL);
    release_error=0;
    assert(esp_vision_display_release_panel()==0);
    assert(!s_display.panel_leased && released==2);
    assert(esp_vision_display_owner()==ESP_VISION_DISPLAY_OWNER_NONE);
    esp_vision_display_release_panel(); assert(released==2);
#if ESP_VISION_LCD_LVGL_SPI
    assert(!s_display.framebuffer && !s_display.framebuffer_size);
    assert(esp_vision_display_submit_canvas()==ESP_ERR_INVALID_STATE);
    assert(esp_vision_display_acquire_panel(100,&io,&panel)==0);
    assert(esp_vision_display_alloc_canvas(&canvas)==0);
    assert(esp_vision_display_release_panel()==0);
#endif
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'panel-lease.c'
            binary = Path(directory) / 'panel-lease'
            source.write_text(harness + owner_type + lease + main)
            for spi in (0, 1):
                subprocess.run([compiler, '-std=c11', '-Wall', '-Wextra', '-Werror',
                                f'-DESP_VISION_LCD_LVGL_SPI={spi}', str(source), '-o', str(binary)],
                               check=True, capture_output=True, text=True)
                subprocess.run([str(binary)], check=True, capture_output=True)

    def test_last_display_frame_errors_and_binary_response(self):
        compiler = shutil.which('cc')
        if not compiler:
            self.skipTest('native C compiler unavailable')
        display = (ROOT / 'platform/display.c').read_text()
        view = display[display.index('void esp_vision_display_panel_drawn('):
                       display.index('\nuint32_t esp_vision_display_get_width(')]
        control = (ROOT / 'platform/ev_control_transport.c').read_text()
        handler = control[control.index('static esp_err_t ev_control_send_debug_capture_screen('):
                          control.index('\nstatic esp_err_t ev_control_send_storage_writer_control(')]
        prelude = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>
typedef int esp_err_t;
#define ESP_OK 0
#define ESP_ERR_INVALID_ARG 1
#define ESP_ERR_NOT_SUPPORTED 2
#define ESP_ERR_INVALID_STATE 3
#define PIXFORMAT_RGB565 4
#define ESP_VISION_JPEG_QUALITY_LOW 60
#define ESP_VISION_LCD_WIDTH PANEL_WIDTH
#define ESP_VISION_LCD_HEIGHT 240
typedef struct { int w, h, pixfmt; size_t size; uint8_t *data; } image_t;
typedef void *esp_lcd_panel_handle_t;
static struct { bool ready, frame_valid, painting, panel_leased, panel_draw_failed; void *panel_handle;
                uint16_t *framebuffer; int width, height; size_t framebuffer_size; } s_display;
static uint16_t pixels[6] = {0xf800,0x07e0,0x001f,0xffff,0,0x1234};
#if ESP_VISION_LCD_SINGLE_RGB565_FB
static int esp_lcd_rgb_panel_get_frame_buffer(void *panel, unsigned count, void **out) {
    assert(panel==pixels && count==1);
    *out=pixels;
    return ESP_OK;
}
#endif
static uint8_t jpeg[] = {0xff,0xd8,0xff,0xd9};
static const char *error_code;
static int encode_result, sends, quality;
static uint32_t ev_control_json_get_u32(const char *request, const char *key, uint32_t fallback) {
    (void)key; return strcmp(request,"invalid") == 0 ? 101 : fallback;
}
static const char *esp_err_to_name(int err) { (void)err; return "test"; }
static int ev_control_send_error(const char *method, uint32_t seq, const char *code, const char *message) {
    assert(strcmp(method,"debug.capture_screen") == 0 && seq == 7);
    (void)message; error_code=code; return -1;
}
static int esp_vision_jpeg_encode(const image_t *frame, int q, uint8_t **out, size_t *length) {
    assert(frame->w==3 && frame->h==2 && frame->size==sizeof(pixels));
    assert(frame->pixfmt==PIXFORMAT_RGB565 && frame->data==(uint8_t *)pixels);
    assert(memcmp(frame->data,pixels,sizeof(pixels))==0);
    quality=q; *out=jpeg; *length=sizeof(jpeg); return encode_result;
}
static int ev_control_send_binary_rsp(const char *method, const char *mime, const void *data,
                                      size_t size, uint32_t seq, int32_t width, int32_t height) {
    assert(strcmp(method,"debug.capture_screen")==0 && strcmp(mime,"image/jpeg")==0);
    assert(data==jpeg && size==sizeof(jpeg) && seq==7 && width==3 && height==2);
    sends++; return ESP_OK;
}
'''
        main = r'''
int main(void) {
    image_t frame;
    assert(esp_vision_display_get_frame(NULL)==ESP_ERR_INVALID_ARG);
    if (PANEL_WIDTH==0) {
        assert(esp_vision_display_get_frame(&frame)==ESP_ERR_NOT_SUPPORTED);
        ev_control_send_debug_capture_screen(7, "{}");
        assert(strcmp(error_code,"NOT_SUPPORTED")==0 && sends==0);
        return 0;
    }
    assert(esp_vision_display_get_frame(&frame)==ESP_ERR_INVALID_STATE);
    ev_control_send_debug_capture_screen(7,"{}");
    assert(strcmp(error_code,"DISPLAY_NOT_READY")==0 && sends==0);
    s_display.ready=true; s_display.width=3; s_display.height=2;
    s_display.framebuffer=pixels; s_display.framebuffer_size=sizeof(pixels);
    assert(esp_vision_display_get_frame(&frame)==ESP_ERR_INVALID_STATE);
    s_display.frame_valid=true;
    assert(ev_control_send_debug_capture_screen(7,"{}")==ESP_OK);
    assert(sends==1 && quality==60);
    ev_control_send_debug_capture_screen(7,"invalid");
    assert(strcmp(error_code,"INVALID_ARGUMENT")==0 && sends==1);
    encode_result=8;
    ev_control_send_debug_capture_screen(7,"{}");
    assert(strcmp(error_code,"JPEG_FAILED")==0 && sends==1);
    s_display.framebuffer=NULL; s_display.ready=false;
    ev_control_send_debug_capture_screen(7,"{}");
    assert(strcmp(error_code,"DISPLAY_NOT_READY")==0 && sends==1);
#if ESP_VISION_LCD_SINGLE_RGB565_FB
    encode_result=0;
    s_display.panel_handle=pixels; s_display.panel_leased=true;
    s_display.frame_valid=false; s_display.framebuffer_size=0;
    esp_vision_display_panel_drawn(NULL, ESP_OK, true);
    assert(esp_vision_display_get_frame(&frame)==ESP_ERR_INVALID_STATE);
    esp_vision_display_panel_drawn(pixels, ESP_OK, false);
    assert(esp_vision_display_get_frame(&frame)==ESP_ERR_INVALID_STATE);
    esp_vision_display_panel_drawn(pixels, ESP_OK, true);
    assert(ev_control_send_debug_capture_screen(7,"{}")==ESP_OK && sends==2);
    assert(s_display.framebuffer==NULL);
    esp_vision_display_panel_drawn(pixels, ESP_OK, false);
    assert(esp_vision_display_get_frame(&frame)==ESP_ERR_INVALID_STATE);
    esp_vision_display_panel_drawn(pixels, 8, false);
    esp_vision_display_panel_drawn(pixels, ESP_OK, true);
    assert(esp_vision_display_get_frame(&frame)==ESP_ERR_INVALID_STATE);
#endif
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'lcd.c'
            source.write_text(prelude + view + handler + main)
            for panel_width, rgb in ((0, 0), (320, 0), (480, 1)):
                binary = Path(directory) / f'lcd-{panel_width}'
                subprocess.run([compiler, '-std=c11', '-Wall', '-Wextra', '-Werror',
                                f'-DPANEL_WIDTH={panel_width}', f'-DESP_VISION_LCD_SINGLE_RGB565_FB={rgb}',
                                str(source), '-o', str(binary)],
                               check=True, capture_output=True, text=True)
                subprocess.run([str(binary)], check=True, capture_output=True)

    def test_failed_initial_clear_releases_resources_and_allows_retry(self):
        compiler = shutil.which('cc')
        if not compiler:
            self.skipTest('native C compiler unavailable')
        production = (ROOT / 'platform/display.c').read_text()
        init = production[production.index('static esp_err_t display_init(uint32_t'):
                          production.index('\nesp_err_t esp_vision_display_init_shared(')]
        harness = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
typedef int esp_err_t;
#define ESP_OK 0
#define ESP_ERR_NOT_SUPPORTED 1
#define ESP_ERR_INVALID_STATE 2
#define ESP_VISION_LCD_WIDTH 240
#define ESP_VISION_LCD_HEIGHT 240
#include <stddef.h>
static struct { bool ready, panel_leased, boot_splash, shared; uint16_t *framebuffer; size_t framebuffer_size; uint32_t width,height,backlight; int io_handle,panel_handle; } s_display;
static int allocations, releases, clear_result;
static int esp_vision_display_alloc_framebuffer(uint32_t w,uint32_t h) { assert(w==240 && h==240); allocations++; return 0; }
static void esp_vision_display_release_framebuffer(void) { releases++; }
static int esp_vision_board_display_backlight_init(void) { return 0; }
static int esp_vision_board_display_init_panel(uint32_t w,uint32_t h,int *io,int *panel) { (void)w;(void)h;*io=1;*panel=2;return 0; }
static uint32_t esp_vision_display_clamp_backlight(uint32_t level) { return level>100?100:level; }
static void esp_vision_board_display_set_backlight(uint32_t level) { (void)level; }
static int esp_vision_display_set_backlight(uint32_t level) { s_display.backlight=level; return 0; }
static int esp_vision_display_clear(bool off) { assert(!off); return clear_result; }
static void esp_vision_display_deinit(void) { s_display.ready=false;s_display.io_handle=0;s_display.panel_handle=0;esp_vision_display_release_framebuffer(); }
'''
        main = r'''
int main(void) {
    s_display.panel_leased=true;
    assert(esp_vision_display_init(0,0,100)==ESP_ERR_INVALID_STATE);
    assert(allocations==0);
    s_display.panel_leased=false;
    clear_result=7;
    assert(esp_vision_display_init(0,0,100)==7);
    assert(!s_display.ready && s_display.io_handle==0 && s_display.panel_handle==0);
    assert(allocations==1 && releases==1);
    clear_result=0;
    assert(esp_vision_display_init(0,0,100)==0);
    assert(s_display.ready && allocations==2 && releases==1);
    s_display.boot_splash=true;
    assert(esp_vision_display_init(0,0,40)==0);
    assert(!s_display.boot_splash);
    assert(allocations==2 && s_display.backlight==40);
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as directory:
            source=Path(directory)/'display-init.c'
            binary=Path(directory)/'display-init'
            source.write_text(harness+init+main)
            subprocess.run([compiler,'-std=c11','-Wall','-Wextra','-Werror',str(source),'-o',str(binary)],
                           check=True,capture_output=True,text=True)
            subprocess.run([str(binary)],check=True,capture_output=True)
