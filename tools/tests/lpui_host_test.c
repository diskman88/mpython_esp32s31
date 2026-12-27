// SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
// SPDX-License-Identifier: Apache-2.0
#include <assert.h>
#include <string.h>
#include "lpui.h"

int main(void)
{
    lpui_rect_t regions[] = {{0, 0, 4, 4}, {4, 0, 4, 4}, {30, 30, 2, 2}};
    lpui_rect_t r = {8, 0, 4, 4};
    assert(lpui_merge(&r, regions, 3) == 3);
    assert(r.x == 0 && r.w == 12 && r.h == 4);
    lpui_rect_t costly = {0, 0, 1, 100};
    r = (lpui_rect_t) {
        1, 100, 100, 1
    };
    assert(!lpui_merge(&r, &costly, 1));

    uint16_t px[16][16] = {0};
    uint16_t *base = &px[0][0];
    r = (lpui_rect_t) {
        2, 2, 12, 12
    };
    lpui_box(base, 16, 16, r, 0xf800, 0x001f, 4, 255, 0);
    assert(px[2][8] == 0xf800 && px[13][8] == 0x001f);
    assert(px[2][2] == 0 && px[2][4] > 0 && px[2][4] < 0xf800);
    assert(px[7][8] & 31);
    assert(px[7][8] >> 11);
    memset(px, 0xff, sizeof(px));
    lpui_box(base, 16, 16, r, 0, 0, 2, 128, 2);
    assert(px[1][7] == 0xffff && px[2][7] < 0xffff && px[2][7] > px[3][7]);
    assert(px[7][7] == 0x7bef);
    r = (lpui_rect_t) {
        15, 15, 50, 50
    };
    lpui_box(base, 16, 16, r, 0, 0, 0, 255, 0);
    assert(px[15][15] == 0 && px[15][14] == 0xffff);
    const uint16_t tile[] = {0, 0xf800, 0x07e0, 0, 0x001f, 0xffff};
    memset(px, 0, sizeof(px));
    lpui_blit(base + 17, 16, tile + 1, 3, 2, 2, 255);
    assert(px[1][1] == 0xf800 && px[1][2] == 0x07e0);
    assert(px[2][1] == 0x001f && px[2][2] == 0xffff && !px[2][3]);
    lpui_blit(base, 16, tile + 5, 1, 1, 1, 128);
    assert(px[0][0] == 0x8410 && px[0][1] == 0);
    return 0;
}
