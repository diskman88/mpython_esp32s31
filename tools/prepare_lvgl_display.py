#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Prepare the pinned LVGL display port for VM exceptions and error reporting."""

import hashlib
import sys
from pathlib import Path

EXPECTED = 'cbd3f4fb0ab154edb11c236b07f810c78bff4a972a0f98000129d8bfe9c2776f'


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError('unexpected esp_lvgl_port display source layout')
    return source.replace(old, new, 1)


def prepare(source):
    if hashlib.sha256(source.encode()).hexdigest() != EXPECTED:
        raise ValueError('unexpected esp_lvgl_port 2.9.2 display source hash')
    source = replace_once(source, '#include "esp_lvgl_port_priv.h"',
                          '#include "esp_lvgl_port_priv.h"\n#include "py/nlr.h"\n'
                          'extern void esp_vision_lvgl_record_display_error(esp_err_t err);\n'
                          'extern void esp_vision_display_panel_drawn(esp_lcd_panel_handle_t, esp_err_t, bool);')
    start = source.index('static lv_display_t *lvgl_port_add_disp_priv(', source.index('void lvgl_port_flush_ready('))
    end = source.index('\n#if LVGL_PORT_HANDLE_FLUSH_READY', start)
    body = source[start:end]
    body = replace_once(body, '    esp_err_t ret = ESP_OK;\n    lv_display_t *disp = NULL;',
                        '    volatile esp_err_t ret = ESP_OK;\n    lv_display_t * volatile disp = NULL;\n'
                        '    lv_display_t *previous_display = NULL;\n'
                        '    bool display_started = false;\n    volatile bool nlr_active = false;\n    nlr_buf_t nlr;')
    body = replace_once(body, '        if (disp_cfg->double_buffer) {\n',
                        '        disp_ctx->draw_buffs[0] = buf1;\n        if (disp_cfg->double_buffer) {\n')
    body = replace_once(body, '    disp = lv_display_create(disp_cfg->hres, disp_cfg->vres);',
                        '    previous_display = lv_display_get_next(NULL);\n'
                        '    display_started = true;\n'
                        '    if (nlr_push(&nlr) != 0) {\n'
                        '        nlr_active = false;\n        ret = ESP_ERR_NO_MEM;\n        goto err;\n    }\n'
                        '    nlr_active = true;\n'
                        '    disp = lv_display_create(disp_cfg->hres, disp_cfg->vres);\n'
                        '    ESP_GOTO_ON_FALSE(disp, ESP_ERR_NO_MEM, err, TAG, "LVGL display allocation failed");')
    body = replace_once(body,
                        '        ESP_RETURN_ON_FALSE(display_color_format == LV_COLOR_FORMAT_RGB565\n'
                        '                            || display_color_format == LV_COLOR_FORMAT_I1, NULL, TAG,',
                        '        ESP_GOTO_ON_FALSE(display_color_format == LV_COLOR_FORMAT_RGB565\n'
                        '                          || display_color_format == LV_COLOR_FORMAT_I1, ESP_ERR_INVALID_ARG, err, TAG,')
    body = replace_once(body, 'err:\n    if (ret != ESP_OK) {\n        if (disp_ctx->draw_buffs[0]) {',
                        'err:\n    if (nlr_active) {\n        nlr_pop();\n    }\n'
                        '    if (ret != ESP_OK) {\n'
                        '        if (display_started) {\n'
                        '            lv_display_t *partial = lv_display_get_next(NULL);\n'
                        '            while (partial != NULL && partial != previous_display) {\n'
                        '                lv_display_delete(partial);\n'
                        '                partial = lv_display_get_next(NULL);\n'
                        '            }\n'
                        '        }\n        disp = NULL;\n        if (disp_ctx && disp_ctx->draw_buffs[0]) {')
    for field in ('draw_buffs[1]', 'draw_buffs[2]', 'oled_buffer'):
        body = replace_once(body, '        if (disp_ctx->' + field + ') {',
                            '        if (disp_ctx && disp_ctx->' + field + ') {')
    source = source[:start] + body + source[end:]
    source = replace_once(source, '''        if (rgb_cfg->flags.bb_mode && (ESP_IDF_VERSION >= ESP_IDF_VERSION_VAL(5, 1, 2))) {
            ESP_ERROR_CHECK(esp_lcd_rgb_panel_register_event_callbacks(disp_ctx->panel_handle, &bb_cbs, disp_ctx));
        } else {
            ESP_ERROR_CHECK(esp_lcd_rgb_panel_register_event_callbacks(disp_ctx->panel_handle, &vsync_cbs, disp_ctx));
        }''', '''        esp_err_t callback_ret = esp_lcd_rgb_panel_register_event_callbacks(
            disp_ctx->panel_handle,
            rgb_cfg->flags.bb_mode ? &bb_cbs : &vsync_cbs, disp_ctx);
        if (callback_ret != ESP_OK) {
            lvgl_port_remove_disp(disp);
            disp = NULL;
        }''')
    start = source.index('lv_display_t *lvgl_port_add_disp_rgb(')
    end = source.index('\nesp_err_t lvgl_port_remove_disp(', start)
    body = source[start:end]
    body = replace_once(body, '        lvgl_port_disp_rotation_update(disp_ctx);',
                        '        if (disp != NULL) {\n            lvgl_port_disp_rotation_update(disp_ctx);\n        }')
    source = source[:start] + body + source[end:]
    source = replace_once(source, '''            esp_lcd_panel_draw_bitmap(disp_ctx->panel_handle, 0, 0, lv_display_get_horizontal_resolution(drv),
                                      lv_display_get_vertical_resolution(drv), color_map);
            /* Waiting for the last frame buffer to complete transmission */
            xSemaphoreTake(disp_ctx->trans_sem, 0);
            xSemaphoreTake(disp_ctx->trans_sem, portMAX_DELAY);''', '''            esp_err_t draw_ret = esp_lcd_panel_draw_bitmap(disp_ctx->panel_handle, 0, 0,
                lv_display_get_horizontal_resolution(drv), lv_display_get_vertical_resolution(drv), color_map);
            if (draw_ret == ESP_OK) {
                xSemaphoreTake(disp_ctx->trans_sem, 0);
                xSemaphoreTake(disp_ctx->trans_sem, portMAX_DELAY);
            } else {
                esp_vision_lvgl_record_display_error(draw_ret);
            }''')
    source = replace_once(source,
                          '        esp_lcd_panel_draw_bitmap(disp_ctx->panel_handle, offsetx1, offsety1, offsetx2 + 1, offsety2 + 1, color_map);',
                          '        esp_err_t draw_ret = esp_lcd_panel_draw_bitmap(disp_ctx->panel_handle, offsetx1, offsety1, offsetx2 + 1, offsety2 + 1, color_map);\n'
                          '        esp_vision_display_panel_drawn(disp_ctx->panel_handle, draw_ret, lv_display_flush_is_last(drv));\n'
                          '        if (draw_ret != ESP_OK) {\n            esp_vision_lvgl_record_display_error(draw_ret);\n        }')
    return source


if __name__ == '__main__':
    try:
        original, output = map(Path, sys.argv[1:])
        output.write_text(prepare(original.read_text(encoding='utf-8')), encoding='utf-8')
    except (OSError, ValueError) as error:
        sys.exit(str(error))
