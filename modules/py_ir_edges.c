/*
 * SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
 *
 * SPDX-License-Identifier: Apache-2.0
 */

// Timestamp Z20 P16 at interrupt entry, independent of MicroPython scheduling.
#include "py/runtime.h"
#include "py/smallint.h"
#include "py/mperrno.h"
#include "driver/gpio.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "boardconfig.h"

#define EDGE_COUNT 256
static portMUX_TYPE lock = portMUX_INITIALIZER_UNLOCKED;
static uint32_t edges[EDGE_COUNT];
static unsigned head, tail;
static bool active, overflow;

static void capture_edge(void *arg)
{
    uint32_t tick = (uint32_t)esp_timer_get_time() & (MICROPY_PY_TIME_TICKS_PERIOD - 1);
    portENTER_CRITICAL_ISR(&lock);
    if (active) {
        if (head - tail == EDGE_COUNT) {
            tail++;
            overflow = true;
        }
        edges[head++ % EDGE_COUNT] = tick;
    }
    portEXIT_CRITICAL_ISR(&lock);
}

void esp_vision_ir_edges_stop(void)
{
    portENTER_CRITICAL(&lock);
    bool remove = active;
    active = false;
    portEXIT_CRITICAL(&lock);
    if (remove) {
        gpio_isr_handler_remove(ESP_VISION_IR_RX_GPIO);
        gpio_set_intr_type(ESP_VISION_IR_RX_GPIO, GPIO_INTR_DISABLE);
    }
}

static mp_obj_t start(mp_obj_t pin)
{
    if (mp_obj_get_int(pin) != ESP_VISION_IR_RX_GPIO) {
        mp_raise_ValueError(MP_ERROR_TEXT("expected P16"));
    }
    if (active) {
        mp_raise_OSError(MP_EBUSY);
    }
    // The port owns the shared ISR service. Register only this input.
    head = tail = 0;
    overflow = false;
    if (gpio_set_intr_type(ESP_VISION_IR_RX_GPIO, GPIO_INTR_NEGEDGE) != ESP_OK ||
            gpio_isr_handler_add(ESP_VISION_IR_RX_GPIO, capture_edge, NULL) != ESP_OK) {
        gpio_set_intr_type(ESP_VISION_IR_RX_GPIO, GPIO_INTR_DISABLE);
        mp_raise_OSError(MP_EIO);
    }
    portENTER_CRITICAL(&lock);
    active = true;
    portEXIT_CRITICAL(&lock);
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(start_obj, start);

static mp_obj_t pop(void)
{
    mp_int_t tick = -2;
    portENTER_CRITICAL(&lock);
    if (overflow) {
        overflow = false;
        tick = -1;  // decoder must resynchronise on the next leader
    } else if (head != tail) {
        tick = edges[tail++ % EDGE_COUNT];
    }
    portEXIT_CRITICAL(&lock);
    return tick == -2 ? mp_const_none : MP_OBJ_NEW_SMALL_INT(tick);
}
static MP_DEFINE_CONST_FUN_OBJ_0(pop_obj, pop);

static mp_obj_t stop(void)
{
    esp_vision_ir_edges_stop();
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(stop_obj, stop);

static const mp_rom_map_elem_t ir_globals_table[] = {
    { MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR__ir_edges) },
    { MP_ROM_QSTR(MP_QSTR_gpio), MP_ROM_INT(ESP_VISION_IR_RX_GPIO) },
    { MP_ROM_QSTR(MP_QSTR_start), MP_ROM_PTR(&start_obj) },
    { MP_ROM_QSTR(MP_QSTR_pop), MP_ROM_PTR(&pop_obj) },
    { MP_ROM_QSTR(MP_QSTR_stop), MP_ROM_PTR(&stop_obj) },
};
static MP_DEFINE_CONST_DICT(ir_globals, ir_globals_table);
const mp_obj_module_t mp_module_ir_edges = {
    .base = { &mp_type_module },
    .globals = (mp_obj_dict_t *) &ir_globals,
};
MP_REGISTER_MODULE(MP_QSTR__ir_edges, mp_module_ir_edges);
