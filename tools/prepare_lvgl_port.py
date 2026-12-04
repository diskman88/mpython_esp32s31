#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Prepare the pinned LVGL port to schedule LVGL work on the MicroPython VM."""

import hashlib
import sys
from pathlib import Path

EXPECTED = '56786f24776875f98bd6d271acda944701c52deea266060cc4365402475cf735'


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError('unexpected esp_lvgl_port source layout')
    return source.replace(old, new, 1)


def prepare(source):
    if hashlib.sha256(source.encode()).hexdigest() != EXPECTED:
        raise ValueError('unexpected esp_lvgl_port 2.9.2 source hash')
    source = replace_once(source, 'static lvgl_port_ctx_t lvgl_port_ctx;',
                          'static lvgl_port_ctx_t lvgl_port_ctx;\n'
                          'static SemaphoreHandle_t s_vm_port_done;\n'
                          'static bool s_vm_port_task_created;\n'
                          'extern void esp_vision_lvgl_schedule(void);')
    source = replace_once(source, '    bool                running;', '    volatile bool       running;')
    source = replace_once(source, '    /* Task queue */\n',
                          '    s_vm_port_done = xSemaphoreCreateBinary();\n'
                          '    ESP_GOTO_ON_FALSE(s_vm_port_done, ESP_ERR_NO_MEM, err, TAG, "Create completion semaphore fail!");\n'
                          '    /* Task queue */\n')
    source = replace_once(source, '    BaseType_t res;\n',
                          '    lvgl_port_ctx.running = true;\n    BaseType_t res;\n')
    source = replace_once(source, '    // Wait until taskLVGL starts\n',
                          '    s_vm_port_task_created = true;\n    // Wait until taskLVGL starts\n')
    source = replace_once(source, '    if (ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(5000)) == 0) {\n',
                          '    if (ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(5000)) == 0 || !lvgl_port_ctx.running) {\n')
    start = source.index('esp_err_t lvgl_port_deinit(void)\n')
    end = source.index('\nbool lvgl_port_lock(', start)
    source = source[:start] + '''esp_err_t lvgl_port_deinit(void)
{
    lvgl_port_ctx.running = false;
    if (s_vm_port_task_created) {
        if (lvgl_port_ctx.lvgl_events != NULL) {
            xEventGroupSetBits(lvgl_port_ctx.lvgl_events, LVGL_PORT_EVENT_USER);
        }
        if (xSemaphoreTake(s_vm_port_done, pdMS_TO_TICKS(5000)) != pdTRUE) {
            return ESP_ERR_TIMEOUT;
        }
        s_vm_port_task_created = false;
    } else {
        lvgl_port_task_deinit();
    }
    if (s_vm_port_done != NULL) {
        vSemaphoreDelete(s_vm_port_done);
        s_vm_port_done = NULL;
    }
    return ESP_OK;
}
''' + source[end:]
    start = source.index('static void lvgl_port_task(void *arg)\n{')
    end = source.index('\nstatic void lvgl_port_task_deinit(void)\n{', start)
    source = source[:start] + '''static void lvgl_port_task(void *arg)
{
    TaskHandle_t task_to_notify = (TaskHandle_t)arg;
    /* The VM initializes LVGL before starting this task. */
    esp_err_t ret = lvgl_port_tick_init();
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "LVGL tick initialization failed: %s", esp_err_to_name(ret));
        lvgl_port_ctx.running = false;
    }
    xTaskNotifyGive(task_to_notify);
    while (lvgl_port_ctx.running) {
        xEventGroupWaitBits(lvgl_port_ctx.lvgl_events, 0xFF, pdTRUE, pdFALSE, pdMS_TO_TICKS(5) ?: 1);
        if (lvgl_port_ctx.running) {
            esp_vision_lvgl_schedule();
        }
    }
    lvgl_port_task_deinit();
    xSemaphoreGive(s_vm_port_done);
    vTaskDeleteWithCaps(NULL);
}
''' + source[end:]
    source = replace_once(source, '    /* Deinitialize LVGL */\n    lv_deinit();\n', '')
    return source


if __name__ == '__main__':
    try:
        original, output = map(Path, sys.argv[1:])
        output.write_text(prepare(original.read_text(encoding='utf-8')), encoding='utf-8')
    except (OSError, ValueError) as error:
        sys.exit(str(error))
