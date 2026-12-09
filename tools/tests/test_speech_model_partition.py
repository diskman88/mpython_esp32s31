# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Check the speech model loader and the board's minimum-size layout."""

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
        with (BOARD / 'port/partitions-16MiB-esp-vision.csv').open() as stream:
            rows = [row for row in csv.reader(line for line in stream if not line.startswith('#')) if row]
        entries = {row[0].strip(): (int(row[3], 0), int(row[4], 0)) for row in rows}
        self.assertEqual(entries['factory'], (0x10000, 0x800000))
        self.assertEqual(entries['ffat'][0], 0x810000)
        for name, size in (('srmodel', 2972489), ('ttsmodel', 2938039)):
            self.assertEqual(entries[name][1], (size + 4095) // 4096 * 4096)
        self.assertEqual(entries['ffat'][0] + entries['ffat'][1], entries['srmodel'][0])
        self.assertEqual(entries['srmodel'][0] + entries['srmodel'][1], entries['ttsmodel'][0])
        self.assertEqual(sum(entries['ttsmodel']), 0x1000000)

    def test_loader_success_and_failures(self):
        compiler = shutil.which('cc')
        if not compiler:
            self.skipTest('C compiler unavailable')
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / 'speech_model_test'
            subprocess.run([compiler, '-std=c11', '-Wall', '-Wextra', '-Werror',
                            '-I' + str(ROOT / 'tools/tests/speech_model_stubs'), '-I' + str(BOARD),
                            str(BOARD / 'speech_model.c'), str(ROOT / 'tools/tests/speech_model_host_test.c'),
                            '-o', str(executable)], check=True)
            subprocess.run([str(executable)], check=True)
