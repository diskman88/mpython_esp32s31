# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Exercise the production image shape rasterizers with clipped buffers."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
HEADER = '''#include <stdint.h>
typedef struct { int w, h; unsigned char *data; } image_t;
void imlib_set_pixel(image_t *, int, int, int);
void imlib_draw_line(image_t *, int, int, int, int, int, int);
'''
MAIN = r'''
#include <assert.h>
#include <stdlib.h>
#include <string.h>
#include "esp_vision_shapes.h"
void imlib_set_pixel(image_t *i, int x, int y, int c) {
    if(x >= 0 && y >= 0 && x < i->w && y < i->h) i->data[y*i->w+x]=c;
}
void imlib_draw_line(image_t *img, int x, int y, int x1, int y1, int c, int th) {
    (void)th; int dx=abs(x1-x), dy=-abs(y1-y), sx=x<x1?1:-1, sy=y<y1?1:-1, e=dx+dy;
    for (;;) { imlib_set_pixel(img,x,y,c); if(x==x1 && y==y1) break;
        int e2=2*e; if(e2>=dy) {e+=dy;x+=sx;} if(e2<=dx) {e+=dx;y+=sy;} }
}
int main(void) {
    unsigned char pixels[400]={0}; image_t img={20,20,pixels};
    esp_vision_point_t triangle[]={{2,2},{16,2},{2,16}};
    esp_vision_draw_polygon(&img,triangle,3,1,true);
    assert(pixels[3*20+3] == 1 && pixels[17*20+17] == 0);
    memset(pixels,0,sizeof pixels);
    esp_vision_draw_round_rect(&img,2,2,16,16,4,1,false);
    assert(pixels[2*20+2] == 0 && pixels[2*20+8] == 1 && pixels[10*20+10] == 0);
    esp_vision_draw_round_rect(&img,-5,-5,10,10,3,2,true);
    assert(pixels[0] == 2 && pixels[19*20+19] == 0);
    memset(pixels,0,sizeof pixels);
    esp_vision_draw_circle_quadrants(&img,10,10,6,1,3);
    assert(pixels[4*20+10] == 3 && pixels[10*20+4] == 3 && pixels[16*20+10] == 0);
    return 0;
}
'''


class ImageShapesTests(unittest.TestCase):
    def test_production_rasterizers(self):
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            (temp / 'imlib.h').write_text(HEADER)
            (temp / 'main.c').write_text(MAIN)
            binary = temp / 'test'
            subprocess.run(['cc', '-std=c11', '-Wall', '-Werror', '-I', str(temp), '-I', str(ROOT / 'platform'),
                            str(ROOT / 'platform/esp_vision_shapes.c'), str(temp / 'main.c'), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True)


if __name__ == '__main__':
    unittest.main()
