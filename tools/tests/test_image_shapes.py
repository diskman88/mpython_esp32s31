# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Exercise the production image shape rasterizers with clipped buffers."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
HEADER = '''#include <stdint.h>
enum { PIXFORMAT_BINARY, PIXFORMAT_GRAYSCALE, PIXFORMAT_RGB565 };
typedef struct { int w, h; unsigned char *data; int pixfmt; } image_t;
void imlib_draw_rectangle(image_t *, int, int, int, int, int, int, bool);
void imlib_set_pixel(image_t *, int, int, int);
void imlib_draw_line(image_t *, int, int, int, int, int, int);
'''
SUPPORT = r'''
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
'''
MAIN = SUPPORT + r'''
int main(void) {
    unsigned char pixels[400]={0}; image_t img={20,20,pixels,PIXFORMAT_GRAYSCALE};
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


QR_MAIN = SUPPORT + r'''
#include <limits.h>
#include <stdio.h>

void imlib_draw_rectangle(image_t *img, int x, int y, int w, int h, int c, int thickness, bool fill) {
    assert(thickness == 1 && fill && x >= 0 && y >= 0 && x + w <= img->w && y + h <= img->h);
    int white = img->pixfmt == PIXFORMAT_BINARY ? 1 : img->pixfmt == PIXFORMAT_GRAYSCALE ? 255 : 65535;
    assert(c == white || c == 0);
    for (int row = y; row < y + h; row++)
        memset(img->data + row * img->w + x, c ? 255 : 0, w);
}

int main(int argc, char **argv) {
    assert(argc == 2);
    unsigned char pixels[184 * 184], data[107];
    image_t img = {184, 184, pixels, PIXFORMAT_GRAYSCALE};
    memset(data, 'X', sizeof(data));
    memset(pixels, 42, sizeof(pixels));
    assert(!esp_vision_draw_qrcode(&img, 0, 0, data, 107, 4));
    assert(!esp_vision_draw_qrcode(&img, 5, 0, data, 106, 4));
    assert(!esp_vision_draw_qrcode(&img, 0, -1, data, 1, 4));
    assert(!esp_vision_draw_qrcode(&img, 0, 0, data, 1, 0));
    assert(!esp_vision_draw_qrcode(&img, 0, 0, data, 1, INT_MAX));
    for (size_t i = 0; i < sizeof(pixels); i++) assert(pixels[i] == 42);

    FILE *out = fopen(argv[1], "wb");
    assert(out);
    const uint8_t str[] = "Labplus \xe4\xb8\xad\xe6\x96\x87";
    for (int fmt = 0; fmt < 3; fmt++) {
        img.pixfmt = fmt;
        memset(pixels, 42, sizeof(pixels));
        int side = fmt == 2 ? 180 : 116;
        assert(esp_vision_draw_qrcode(&img, 4, 4, fmt == 2 ? data : str, fmt == 2 ? 106 : sizeof(str)-1, 4));
        for (int y = 0; y < img.h; ++y) {
            for (int x = 0; x < img.w; ++x) {
                int pixel = pixels[y * img.w + x];
                if (x < 4 || y < 4 || x >= 4 + side || y >= 4 + side) assert(pixel == 42);
                else if (x < 20 || y < 20 || x >= side - 12 || y >= side - 12) assert(pixel == 255);
                else assert(pixel == 0 || pixel == 255);
            }
        }
        assert(pixels[20 * img.w + 20] == 0);
        assert(fwrite(pixels, 1, sizeof(pixels), out) == sizeof(pixels));
    }
    return fclose(out);
}
'''


class ImageShapesTests(unittest.TestCase):
    def test_production_rasterizers(self):
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            (temp / 'imlib.h').write_text(HEADER)
            (temp / 'main.c').write_text(MAIN)
            binary = temp / ('test.exe' if os.name == 'nt' else 'test')
            subprocess.run(['cc', '-std=c11', '-Wall', '-Werror', '-I', str(temp), '-I', str(ROOT / 'platform'),
                            str(ROOT / 'platform/esp_vision_shapes.c'), str(temp / 'main.c'), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True)

    @unittest.skipUnless(os.environ.get('ESP_VISION_LVGL_DIR'), 'requires the LVGL 9.5 component directory')
    def test_draw_qrcode(self):
        lvgl = Path(os.environ['ESP_VISION_LVGL_DIR'])
        with tempfile.TemporaryDirectory() as folder:
            temp = Path(folder)
            (temp / 'imlib.h').write_text(HEADER)
            (temp / 'main.c').write_text(QR_MAIN)
            binary = temp / ('qr.exe' if os.name == 'nt' else 'qr')
            subprocess.run(['cc', '-std=c11', '-DESP_VISION_ENABLE_LVGL_EXPERIMENTAL=1',
                            '-DLV_CONF_SKIP=1', '-DLV_USE_QRCODE=1', '-I', str(lvgl), '-I', str(temp),
                            '-I', str(ROOT / 'platform'), str(ROOT / 'platform/esp_vision_shapes.c'),
                            str(lvgl / 'src/libs/qrcode/qrcodegen.c'), str(temp / 'main.c'),
                            '-o', str(binary)], check=True)
            output = temp / 'images.raw'
            subprocess.run([str(binary), str(output)], check=True)
            pixels = output.read_bytes()
            size = 184 * 184
            self.assertEqual(pixels[:size], pixels[size:2 * size])
            # Optionally verify the actual payload using an independent reader.
            try:
                import zxingcpp
                from PIL import Image
            except ImportError:
                return
            for i, content in enumerate(('Labplus 中文'.encode(), 'Labplus 中文'.encode(), b'X' * 106)):
                img = Image.frombytes('L', (184, 184), pixels[i * size:(i + 1) * size])
                self.assertEqual(zxingcpp.read_barcode(img).bytes, content)


if __name__ == '__main__':
    unittest.main()
