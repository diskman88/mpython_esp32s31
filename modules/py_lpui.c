// SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
// SPDX-License-Identifier: Apache-2.0
#include "py/runtime.h"
#include "py/objlist.h"
#include "py_helper.h"
#include "display.h"
#include "lpui.h"

static int coordinate(mp_obj_t obj)
{
    if (!mp_obj_is_small_int(obj)) {
        mp_raise_TypeError(MP_ERROR_TEXT("integer required"));
    }
    int n = MP_OBJ_SMALL_INT_VALUE(obj);
    if (n < 0 || n > INT16_MAX) {
        mp_raise_ValueError(MP_ERROR_TEXT("invalid LPUI coordinate"));
    }
    return n;
}

static lpui_rect_t bounds(const mp_obj_t *args)
{
    lpui_rect_t r = {coordinate(args[0]), coordinate(args[1]), coordinate(args[2]), coordinate(args[3])};
    if (r.x + r.w > INT16_MAX || r.y + r.h > INT16_MAX) {
        mp_raise_ValueError(MP_ERROR_TEXT("LPUI bounds overflow"));
    }
    return r;
}

static mp_obj_t add_region(size_t n_args, const mp_obj_t *args)
{
    (void)n_args;
    if (args[0] == mp_const_none) {
        return mp_const_none;
    }
    if (!mp_obj_is_type(args[0], &mp_type_list)) {
        mp_raise_TypeError(MP_ERROR_TEXT("expected a region list"));
    }
    mp_obj_list_t *list = MP_OBJ_TO_PTR(args[0]);
    lpui_rect_t rects[ESP_VISION_DISPLAY_MAX_REGIONS];
    if (list->len > MP_ARRAY_SIZE(rects)) {
        return mp_const_none;
    }
    for (size_t i = 0; i < list->len; ++i) {
        mp_obj_t *items;
        mp_obj_get_array_fixed_n(list->items[i], 4, &items);
        rects[i] = bounds(items);
    }
    lpui_rect_t r = bounds(args + 1);
    uint32_t mask = lpui_merge(&r, rects, list->len);
    mp_obj_t values[] = {MP_OBJ_NEW_SMALL_INT(r.x), MP_OBJ_NEW_SMALL_INT(r.y),
                         MP_OBJ_NEW_SMALL_INT(r.w), MP_OBJ_NEW_SMALL_INT(r.h)
                        };
    mp_obj_t result = mp_obj_new_tuple(4, values);
    if (mask) {
        size_t kept = 0;
        for (size_t i = 0; i < list->len; ++i) {
            if (!(mask & (1u << i))) {
                list->items[kept++] = list->items[i];
            }
        }
        while (list->len > kept) {
            list->items[--list->len] = MP_OBJ_NULL;
        }
    }
    return mp_obj_list_append(args[0], result);
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(add_region_obj, 5, 5, add_region);

static mp_obj_t draw_box(size_t n_args, const mp_obj_t *args)
{
    image_t *img = py_helper_arg_to_image(args[0], ARG_IMAGE_MUTABLE);
    lpui_rect_t rect = bounds(args + 1);
    int radius = coordinate(args[6]);
    int alpha = coordinate(args[8]);
    int shadow = coordinate(args[9]);
    if (img->pixfmt != PIXFORMAT_RGB565 || !img->data || alpha > 255 ||
            shadow * 2 >= rect.w || shadow * 2 >= rect.h) {
        mp_raise_ValueError(MP_ERROR_TEXT("invalid RGB565 box"));
    }
    int top = py_helper_keyword_color(img, n_args, args, 5, NULL, 0);
    int bottom = args[7] == mp_const_none ? top : py_helper_keyword_color(img, n_args, args, 7, NULL, top);
    lpui_box((uint16_t *)img->data, img->w, img->h, rect, top, bottom, radius, alpha, shadow);
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(draw_box_obj, 10, 10, draw_box);

// Return false for formats or aliases that require the general imlib compositor.
static mp_obj_t blit(size_t n_args, const mp_obj_t *args)
{
    (void)n_args;
    image_t *dst = py_helper_arg_to_image(args[0], ARG_IMAGE_MUTABLE);
    image_t *src = py_helper_arg_to_image(args[1], ARG_IMAGE_ANY);
    if (src->pixfmt != PIXFORMAT_RGB565 || dst->pixfmt != PIXFORMAT_RGB565 ||
            !dst->data || !src->data) {
        return mp_const_false;
    }
    uintptr_t a = (uintptr_t)dst->data, b = (uintptr_t)src->data;
    if (a < b + image_size(src) && b < a + image_size(dst)) {
        return mp_const_false;
    }
    int x = coordinate(args[2]);
    int y = coordinate(args[3]);
    lpui_rect_t r = {0, 0, src->w, src->h};
    if (args[4] != mp_const_none) {
        mp_obj_t *items;
        mp_obj_get_array_fixed_n(args[4], 4, &items);
        r = bounds(items);
    }
    int alpha = coordinate(args[5]);
    if (!r.w || !r.h || r.x + r.w > src->w || r.y + r.h > src->h ||
            x + r.w > dst->w || y + r.h > dst->h || alpha > 255) {
        return mp_const_false;
    }
    lpui_blit((uint16_t *)dst->data + y * dst->w + x, dst->w,
              (uint16_t *)src->data + r.y * src->w + r.x, src->w, r.w, r.h, alpha);
    return mp_const_true;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(blit_obj, 6, 6, blit);

static const mp_rom_map_elem_t lpui_globals[] = {
    {MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR__lpui)},
    {MP_ROM_QSTR(MP_QSTR_add_region), MP_ROM_PTR(&add_region_obj)},
    {MP_ROM_QSTR(MP_QSTR_blit), MP_ROM_PTR(&blit_obj)},
    {MP_ROM_QSTR(MP_QSTR_box), MP_ROM_PTR(&draw_box_obj)},
};
static MP_DEFINE_CONST_DICT(lpui_dict, lpui_globals);

const mp_obj_module_t lpui_module = {
    .base = {&mp_type_module},
    .globals = (mp_obj_dict_t *) &lpui_dict,
};
MP_REGISTER_MODULE(MP_QSTR__lpui, lpui_module);
