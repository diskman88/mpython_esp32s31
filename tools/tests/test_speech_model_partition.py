# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Check the speech model loader and the board's shared FAT layout."""

import csv
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
BOARD = ROOT / 'boards/LABPLUS_LEDONG_MAX_S31'


class SpeechModelPartitionTests(unittest.TestCase):
    def test_partition_layout(self):
        for mib in (16, 32):
            with self.subTest(mib=mib):
                self.check_layout(mib)

    def check_layout(self, mib):
        table = f'partitions-{mib}MiB-esp-vision.csv'
        config = (BOARD / f'port/sdkconfig.flash{mib}').read_text()
        self.assertIn(f'CONFIG_ESPTOOLPY_FLASHSIZE_{mib}MB=y', config)
        self.assertIn(f'boards/{BOARD.name}/{table}', config)
        with (BOARD / 'port' / table).open() as stream:
            rows = [row for row in csv.reader(line for line in stream if not line.startswith('#')) if row]
        entries = {row[0].strip(): (int(row[3], 0), int(row[4], 0)) for row in rows}
        self.assertEqual(set(entries), {'nvs', 'phy_init', 'factory', 'ffat'})
        self.assertEqual(entries['factory'], (0x10000, 0x800000 + 500 * 1024))
        self.assertEqual(entries['ffat'][0], sum(entries['factory']))
        self.assertEqual(sum(entries['ffat']), mib * 1024 * 1024)

    def test_loader_success_and_failures(self):
        compiler = shutil.which('cc')
        if not compiler:
            self.skipTest('C compiler unavailable')
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / 'speech_model_test'
            subprocess.run([compiler, '-std=c11', '-Wall', '-Wextra', '-Werror',
                            '-I' + str(ROOT / 'tools/tests/speech_model_stubs'), '-I' + str(ROOT / 'platform'),
                            str(ROOT / 'platform/speech_model.c'), str(ROOT / 'tools/tests/speech_model_host_test.c'),
                            '-o', str(executable)], check=True)
            subprocess.run([str(executable)], check=True)
