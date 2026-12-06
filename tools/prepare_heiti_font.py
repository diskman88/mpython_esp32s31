# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Generate a shared LVGL / standalone font translation unit."""
from pathlib import Path
import sys


def generate(source, font_path):
    start = source.index('static LV_ATTRIBUTE_LARGE_CONST const uint8_t glyph_bitmap[]')
    end = source.index('/*-----------------\n *    KERNING', start)
    tables = source[start:end]
    if tables.count('static const lv_font_fmt_txt_cmap_t cmaps[]') != 1:
        raise ValueError('unexpected font cmap layout')
    return '''#include <stddef.h>
#include <stdint.h>
#include "esp_vision_font.h"
#if ESP_VISION_ENABLE_LVGL_EXPERIMENTAL
#include "lvgl.h"
#include "''' + str(font_path.resolve()) + '''"
#else
#define LV_ATTRIBUTE_LARGE_CONST
typedef struct { uint32_t bitmap_index; uint16_t adv_w; uint8_t box_w, box_h; int8_t ofs_x, ofs_y; } lv_font_fmt_txt_glyph_dsc_t;
typedef struct { uint32_t range_start, range_length, glyph_id_start; const uint16_t *unicode_list; const void *glyph_id_ofs_list; uint32_t list_length; int type; } lv_font_fmt_txt_cmap_t;
enum { LV_FONT_FMT_TXT_CMAP_FORMAT0_TINY, LV_FONT_FMT_TXT_CMAP_FORMAT0_FULL, LV_FONT_FMT_TXT_CMAP_SPARSE_TINY };
''' + tables + '''
#endif

int esp_vision_font_lookup(uint32_t code, esp_vision_glyph_t *out) {
    for (size_t i = 0; i < sizeof(cmaps) / sizeof(cmaps[0]); i++) {
        const lv_font_fmt_txt_cmap_t *m = &cmaps[i];
        if (code < m->range_start || code - m->range_start >= m->range_length) continue;
        uint32_t offset = code - m->range_start;
        uint32_t id;
        if (m->type == LV_FONT_FMT_TXT_CMAP_FORMAT0_TINY) id = m->glyph_id_start + offset;
        else if (m->type == LV_FONT_FMT_TXT_CMAP_FORMAT0_FULL) {
            uint8_t v = ((const uint8_t *)m->glyph_id_ofs_list)[offset];
            if (!v && offset) return 0;
            id = m->glyph_id_start + v;
        } else if (m->type == LV_FONT_FMT_TXT_CMAP_SPARSE_TINY) {
            size_t lo = 0, hi = m->list_length;
            while (lo < hi) { size_t mid = lo + (hi - lo) / 2; if (m->unicode_list[mid] < offset) lo = mid + 1; else hi = mid; }
            if (lo == m->list_length || m->unicode_list[lo] != offset) return 0;
            id = m->glyph_id_start + lo;
        } else return 0;
        if (id >= sizeof(glyph_dsc) / sizeof(glyph_dsc[0])) return 0;
        const lv_font_fmt_txt_glyph_dsc_t *g = &glyph_dsc[id];
        out->bitmap = glyph_bitmap + g->bitmap_index;
        out->width = g->box_w; out->height = g->box_h;
        out->x_offset = g->ofs_x; out->y_offset = g->ofs_y;
        out->advance = (g->adv_w + 8) >> 4;
        return 1;
    }
    return 0;
}
'''


if __name__ == '__main__':
    font_path, output = Path(sys.argv[1]), Path(sys.argv[2])
    content = generate(font_path.read_text(encoding='utf-8'), font_path)
    if not output.exists() or output.read_text(encoding='utf-8') != content:
        output.write_text(content, encoding='utf-8')
