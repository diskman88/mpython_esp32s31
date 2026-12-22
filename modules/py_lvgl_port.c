/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 * SPDX-License-Identifier: Apache-2.0
 */

#include "py/runtime.h"
#include "py/nlr.h"
#include "freertos/FreeRTOS.h"
#include "esp_lvgl_port.h"
#include "esp_system.h"
#include "display.h"
#include "boardconfig.h"
#if ESP_VISION_ENABLE_LCD_TOUCH
#include "lcd_touch.h"
#endif
#include "preview.h"
#include "py_helper.h"

static portMUX_TYPE s_lock = portMUX_INITIALIZER_UNLOCKED;
static bool s_running;
static bool s_pending;
static unsigned s_generation;
static lv_display_t *s_display;
#if ESP_VISION_ENABLE_LCD_TOUCH
static lv_indev_t *s_touch;
static bool s_touch_owned;
#endif
static bool s_port_started;
static bool s_stopping;
static bool s_in_handler;
static esp_err_t s_touch_error;
static esp_err_t s_display_error;
static mp_obj_t py_lvgl_deinit(void);
static void py_lvgl_raise(esp_err_t err);

bool esp_vision_lvgl_callbacks_suppressed(void)
{
    return s_stopping;
}

void esp_vision_lvgl_record_display_error(esp_err_t err)
{
    if (s_display_error == ESP_OK) {
        s_display_error = err;
    }
}

void esp_vision_lvgl_core_deinit(void)
{
    extern void *mp_lv_roots;
    if (s_port_started) {
        mp_raise_msg(&mp_type_OSError, MP_ERROR_TEXT("release lvgl_port first"));
    }
    if (mp_lv_roots != NULL) {
        s_stopping = true;
        lv_deinit();
        s_stopping = false;
    }
}

void esp_vision_lvgl_display_delete(lv_display_t *display)
{
    if (display == s_display) {
        mp_raise_msg(&mp_type_OSError, MP_ERROR_TEXT("display is owned by lvgl_port"));
    }
    lv_display_delete(display);
}

void esp_vision_lvgl_indev_delete(lv_indev_t *indev)
{
#if ESP_VISION_ENABLE_LCD_TOUCH
    if (indev == s_touch) {
        mp_raise_msg(&mp_type_OSError, MP_ERROR_TEXT("input is owned by lvgl_port"));
    }
#endif
    lv_indev_delete(indev);
}

static mp_obj_t py_lvgl_tick(mp_obj_t generation_in)
{
    unsigned generation = MP_OBJ_SMALL_INT_VALUE(generation_in);
    portENTER_CRITICAL(&s_lock);
    bool run = s_running && generation == s_generation;
    if (run) {
        s_pending = false;
    }
    portEXIT_CRITICAL(&s_lock);
    if (run) {
        nlr_buf_t nlr;
        s_in_handler = true;
        if (nlr_push(&nlr) == 0) {
            lv_timer_handler();
            nlr_pop();
            s_in_handler = false;
        } else {
            s_in_handler = false;
            portENTER_CRITICAL(&s_lock);
            s_running = false;
            s_pending = false;
            s_generation = (s_generation + 1) & 0x00ffffff;
            portEXIT_CRITICAL(&s_lock);
            nlr_jump(nlr.ret_val);
        }
        if (s_display_error != ESP_OK || s_touch_error != ESP_OK) {
            esp_err_t err = s_display_error != ESP_OK ? s_display_error : s_touch_error;
            s_display_error = ESP_OK;
            s_touch_error = ESP_OK;
            portENTER_CRITICAL(&s_lock);
            s_running = false;
            s_pending = false;
            s_generation = (s_generation + 1) & 0x00ffffff;
            portEXIT_CRITICAL(&s_lock);
            py_lvgl_raise(err);
        }
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(py_lvgl_tick_obj, py_lvgl_tick);

void esp_vision_lvgl_schedule(void)
{
    portENTER_CRITICAL(&s_lock);
    bool schedule = s_running && !s_pending;
    unsigned generation = s_generation;
    if (schedule) {
        s_pending = true;
    }
    portEXIT_CRITICAL(&s_lock);
    if (schedule && !mp_sched_schedule(MP_OBJ_FROM_PTR(&py_lvgl_tick_obj), MP_OBJ_NEW_SMALL_INT(generation))) {
        portENTER_CRITICAL(&s_lock);
        if (s_generation == generation) {
            s_pending = false;
        }
        portEXIT_CRITICAL(&s_lock);
    }
}

#if ESP_VISION_ENABLE_LCD_TOUCH
static void py_lvgl_touch_read(lv_indev_t *indev, lv_indev_data_t *data)
{
    (void)indev;
    esp_vision_lcd_touch_point_t points[ESP_VISION_LCD_TOUCH_MAX_POINTS];
    uint8_t count = 0;
    esp_err_t ret = esp_vision_lcd_touch_read(points, &count);
    if (ret != ESP_OK) {
        s_touch_error = ret;
    }
    if (ret == ESP_OK && count > 0) {
        data->point.x = points[0].x;
        data->point.y = points[0].y;
        data->state = LV_INDEV_STATE_PRESSED;
    } else {
        data->state = LV_INDEV_STATE_RELEASED;
    }
}
#endif
static void py_lvgl_raise(esp_err_t err)
{
    mp_raise_msg_varg(&mp_type_OSError, MP_ERROR_TEXT("lvgl port: %s"), esp_err_to_name(err));
}

#if ESP_VISION_LCD_LVGL_SPI
// Direct rendering keeps a complete RGB565 frame for capture and preview.
// The SPI submit path drains DMA before LVGL can write to the buffer again.
static void py_lvgl_spi_flush(lv_display_t *display, const lv_area_t *area, uint8_t *pixels)
{
    (void)area;
    (void)pixels;
    if (lv_display_flush_is_last(display)) {
        esp_vision_lvgl_record_display_error(esp_vision_display_submit_canvas());
    }
    lv_display_flush_ready(display);
}

static void py_lvgl_spi_init(void)
{
    uint16_t *pixels;
    esp_err_t err = esp_vision_display_alloc_canvas(&pixels);
    if (err != ESP_OK) {
        py_lvgl_deinit();
        py_lvgl_raise(err);
    }
    uint32_t width = esp_vision_display_get_width();
    uint32_t height = esp_vision_display_get_height();
    nlr_buf_t nlr;
    if (nlr_push(&nlr) == 0) {
        s_display = lv_display_create(width, height);
        if (s_display != NULL) {
            lv_display_set_color_format(s_display, LV_COLOR_FORMAT_RGB565);
            lv_display_set_buffers(s_display, pixels, NULL, width * height * sizeof(*pixels),
                                   LV_DISPLAY_RENDER_MODE_DIRECT);
            lv_display_set_flush_cb(s_display, py_lvgl_spi_flush);
        }
        nlr_pop();
    } else {
        // The display can be linked before its constructor raises.
        s_display = lv_display_get_next(NULL);
        py_lvgl_deinit();
        nlr_jump(nlr.ret_val);
    }
}
#endif

static mp_obj_t py_lvgl_init(void)
{
    extern void *mp_lv_roots;
    if (s_display != NULL || s_port_started || s_stopping) {
        mp_raise_msg(&mp_type_OSError, MP_ERROR_TEXT("lvgl port already initialized"));
    }
    // Reject an incompatible owner before starting LVGL or touching the panel.
    if (esp_vision_display_owner() == ESP_VISION_DISPLAY_OWNER_DIRECT) {
        mp_raise_msg(&mp_type_OSError, MP_ERROR_TEXT("LCD owned by Display; release with lcd.deinit() before switching"));
    }
#if ESP_VISION_ENABLE_LCD_TOUCH
    if (esp_vision_lcd_touch_in_use()) {
        mp_raise_msg(&mp_type_OSError, MP_ERROR_TEXT("touch in use; release the Touch object with deinit() first"));
    }
#endif
    mp_import_name(MP_QSTR_lvgl, mp_const_none, MP_OBJ_NEW_SMALL_INT(0));
    if (mp_lv_roots == NULL || !lv_is_initialized()) {
        lv_init();
    }
    if (lv_display_get_default() != NULL) {
        mp_raise_msg(&mp_type_OSError, MP_ERROR_TEXT("LVGL already has a display"));
    }
    esp_lcd_panel_io_handle_t io = NULL;
    esp_lcd_panel_handle_t panel = NULL;
    esp_err_t ret = esp_vision_display_acquire_panel(100, &io, &panel);
    if (ret != ESP_OK) {
        py_lvgl_raise(ret);
    }
    lvgl_port_cfg_t port_cfg = ESP_LVGL_PORT_INIT_CONFIG();
    ret = lvgl_port_init(&port_cfg);
    if (ret != ESP_OK) {
        if (lvgl_port_deinit() != ESP_OK) {
            esp_restart();
        }
        esp_err_t release_ret = esp_vision_display_release_panel();
        if (release_ret != ESP_OK) {
            py_lvgl_raise(release_ret);
        }
        py_lvgl_raise(ret);
    }
    s_port_started = true;
    s_stopping = true;
#if ESP_VISION_LCD_LVGL_SPI
    py_lvgl_spi_init();
#else
    const lvgl_port_display_cfg_t display_cfg = {
        .io_handle = io, .panel_handle = panel,
        .buffer_size = esp_vision_display_get_default_width() * 20,
        .hres = esp_vision_display_get_default_width(),
        .vres = esp_vision_display_get_default_height(),
        .color_format = LV_COLOR_FORMAT_RGB565,
        .flags = {.buff_spiram = true},
    };
    const lvgl_port_display_rgb_cfg_t rgb_cfg = {.flags = {.bb_mode = true}};
    s_display = lvgl_port_add_disp_rgb(&display_cfg, &rgb_cfg);
#endif
    s_stopping = false;
    if (s_display == NULL) {
        py_lvgl_deinit();
        mp_raise_msg(&mp_type_OSError, MP_ERROR_TEXT("LVGL display initialization failed"));
    }
#if ESP_VISION_ENABLE_LCD_TOUCH
    ret = esp_vision_lcd_touch_acquire();
    if (ret != ESP_OK) {
        py_lvgl_deinit();
        py_lvgl_raise(ret);
    }
    s_touch_owned = true;
    lv_indev_t *previous_indev = lv_indev_get_next(NULL);
    nlr_buf_t nlr;
    if (nlr_push(&nlr) == 0) {
        s_touch = lv_indev_create();
        nlr_pop();
    } else {
        // LVGL links the zeroed input object before allocating its timer.
        // Recover that partially constructed object if allocation raised.
        lv_indev_t *partial = lv_indev_get_next(NULL);
        if (partial != previous_indev) {
            lv_indev_delete(partial);
        }
        py_lvgl_deinit();
        nlr_jump(nlr.ret_val);
    }
    if (s_touch == NULL) {
        py_lvgl_deinit();
        mp_raise_msg(&mp_type_MemoryError, MP_ERROR_TEXT("LVGL touch allocation failed"));
    }
    lv_indev_set_type(s_touch, LV_INDEV_TYPE_POINTER);
    lv_indev_set_display(s_touch, s_display);
    lv_indev_set_read_cb(s_touch, py_lvgl_touch_read);
#endif
    portENTER_CRITICAL(&s_lock);
    s_generation = (s_generation + 1) & 0x00ffffff;
    s_running = true;
    s_pending = false;
    portEXIT_CRITICAL(&s_lock);
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(py_lvgl_init_obj, py_lvgl_init);

static mp_obj_t py_lvgl_flush(void)
{
    if (!s_running || s_stopping || s_display == NULL || s_in_handler) {
        mp_raise_msg(&mp_type_OSError, MP_ERROR_TEXT("call lvgl_port.flush() from the main loop after init"));
    }
    image_t frame;
    esp_err_t ret = esp_vision_display_get_frame(&frame);
    if (ret == ESP_ERR_INVALID_STATE) {
        // LVGL has not submitted the first complete frame yet.
        return mp_const_false;
    }
    if (ret == ESP_OK) {
        ret = esp_vision_preview_flush(&frame);
    }
    if (ret != ESP_OK) {
        py_lvgl_raise(ret);
    }
    return mp_const_true;
}
static MP_DEFINE_CONST_FUN_OBJ_0(py_lvgl_flush_obj, py_lvgl_flush);

static mp_obj_t py_lvgl_deinit(void)
{
    if (s_in_handler) {
        mp_raise_msg(&mp_type_OSError, MP_ERROR_TEXT("cannot deinitialize inside an LVGL callback"));
    }
    s_stopping = true;
    portENTER_CRITICAL(&s_lock);
    s_running = false;
    s_pending = false;
    s_generation = (s_generation + 1) & 0x00ffffff;
    portEXIT_CRITICAL(&s_lock);
    s_touch_error = ESP_OK;
    s_display_error = ESP_OK;
#if ESP_VISION_ENABLE_LCD_TOUCH
    if (s_touch != NULL) {
        lv_indev_delete(s_touch);
        s_touch = NULL;
    }
    if (s_touch_owned) {
        esp_err_t ret = esp_vision_lcd_touch_release();
        if (ret != ESP_OK) {
            py_lvgl_raise(ret);
        }
        s_touch_owned = false;
    }
#endif
#if ESP_VISION_LCD_LVGL_SPI
    if (s_display != NULL) {
        lv_display_delete(s_display);
        s_display = NULL;
    }
#endif
    esp_err_t release_ret = esp_vision_display_release_panel();
    if (release_ret != ESP_OK) {
        py_lvgl_raise(release_ret);
    }
#if !ESP_VISION_LCD_LVGL_SPI
    if (s_display != NULL) {
        lvgl_port_remove_disp(s_display);
        s_display = NULL;
    }
#endif
    if (s_port_started) {
        esp_err_t ret = lvgl_port_deinit();
        if (ret != ESP_OK) {
            py_lvgl_raise(ret);
        }
        s_port_started = false;
    }
    s_stopping = false;
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(py_lvgl_deinit_obj, py_lvgl_deinit);

void esp_vision_lvgl_soft_reset(void)
{
    extern void *mp_lv_roots;
    nlr_buf_t nlr;
    if (nlr_push(&nlr) == 0) {
        py_lvgl_deinit();
        if (mp_lv_roots != NULL) {
            s_stopping = true;
            lv_deinit();
            s_stopping = false;
        }
        nlr_pop();
    } else {
        // Continuing into gc_sweep_all would leave the port or DMA holding
        // references into the old VM heap. Restart rather than reuse it.
        esp_restart();
    }
}

static const mp_rom_map_elem_t py_lvgl_port_globals_table[] = {
    {MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_lvgl_port)},
    {MP_ROM_QSTR(MP_QSTR_init), MP_ROM_PTR(&py_lvgl_init_obj)},
    {MP_ROM_QSTR(MP_QSTR_flush), MP_ROM_PTR(&py_lvgl_flush_obj)},
    {MP_ROM_QSTR(MP_QSTR_deinit), MP_ROM_PTR(&py_lvgl_deinit_obj)},
};
static MP_DEFINE_CONST_DICT(py_lvgl_port_globals, py_lvgl_port_globals_table);
const mp_obj_module_t mp_module_lvgl_port = {
    .base = {&mp_type_module},
    .globals = (mp_obj_dict_t *) &py_lvgl_port_globals,
};
MP_REGISTER_MODULE(MP_QSTR_lvgl_port, mp_module_lvgl_port);
