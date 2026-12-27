# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Check board-level SPI byte order on a packed, off-origin RGB565 tile."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]

DRIVER = r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
typedef int esp_err_t;
typedef int *esp_lcd_panel_io_handle_t;
typedef struct panel {
    int (*draw_bitmap)(struct panel *, int, int, int, int, const void *);
} esp_lcd_panel_t, *esp_lcd_panel_handle_t;
typedef struct { void *vendor_config; } esp_lcd_panel_dev_config_t;
#define ESP_OK 0
#define ESP_LOGE(...) ((void)0)
#define esp_lcd_panel_set_gap(panel, x, y) ESP_OK
#define esp_lcd_new_panel_co5300 new_panel
#define esp_lcd_new_panel_st7789 new_panel
static int io, draw_error, drain_error, pending;
static esp_lcd_panel_t panel;
static uint16_t pixels[5];
static const uint16_t native[] = {0x1234, 0xf800, 0x07e0, 0x001f, 0x5678};
static const uint16_t wire[] = {0x1234, 0x00f8, 0xe007, 0x1f00, 0x5678};

static int draw(esp_lcd_panel_t *p, int x, int y, int x1, int y1, const void *data) {
    assert(!pending && p == &panel && x == 2 && y == 3 && x1 == 5 && y1 == 4);
    assert(data == pixels + 1 && memcmp(pixels, wire, sizeof(pixels)) == 0);
    pending = 1;
    return draw_error;
}
static int new_panel(int *bus, const esp_lcd_panel_dev_config_t *config, esp_lcd_panel_handle_t *out) {
    assert(bus == &io && config);
    panel.draw_bitmap = draw;
    *out = &panel;
    return ESP_OK;
}
static int esp_lcd_panel_io_tx_param(int *bus, int cmd, const void *data, size_t size) {
    assert(pending && bus == &io && cmd == -1 && !data && !size);
    assert(memcmp(pixels, wire, sizeof(pixels)) == 0);
    pending = 0;
    return drain_error;
}
'''

CASES = r'''
int main(void) {
    esp_lcd_panel_dev_config_t config = {0};
    esp_lcd_panel_handle_t p;
    assert(lcd_panel_factory_entry_t(&io, &config, &p) == ESP_OK);
    for (int i = 0; i < 4; ++i) {
        draw_error = (i & 1) ? 11 : 0;
        drain_error = (i & 2) ? 12 : 0;
        memcpy(pixels, native, sizeof(pixels));
        int result = p->draw_bitmap(p, 2, 3, 5, 4, pixels + 1);
        assert(!pending && result == (drain_error ? drain_error : draw_error));
        assert(memcmp(pixels, drain_error ? wire : native, sizeof(pixels)) == 0);
    }
    return 0;
}
'''


class SpiPanelByteOrderTests(unittest.TestCase):
    def test_dma_drain_precedes_restore_even_on_draw_error(self):
        compiler = shutil.which('cc')
        if not compiler:
            self.skipTest('native C compiler unavailable')
        for name in ('ESP32_S3_EYE', 'ESP32_S31_CHATBOT'):
            with self.subTest(board=name), tempfile.TemporaryDirectory(prefix='spi-panel-') as directory:
                board = (ROOT / 'boards' / name / 'bmgr/setup_device.c').read_text()
                start = board.index('static esp_lcd_panel_io_handle_t')
                callback_end = board.index('\n}', board.index('static esp_err_t esp_vision_', start)) + 2
                factory = board.index('esp_err_t lcd_panel_factory_entry_t(')
                factory_end = board.index('\n}', factory) + 2
                vendor = 'static int s_lcd_vendor_config;' if name == 'ESP32_S31_CHATBOT' else ''
                source = DRIVER + board[start:callback_end] + vendor + board[factory:factory_end] + CASES
                binary = Path(directory) / 'test'
                subprocess.run([compiler, '-std=c11', '-Wall', '-Wextra', '-Werror', '-x', 'c',
                                '-', '-o', str(binary)], input=source, text=True, check=True)
                subprocess.run([str(binary)], check=True)
