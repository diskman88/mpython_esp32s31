# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import struct
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.build_filesystem_image import build_image, find_ffat, stage_files


class FilesystemImageTests(unittest.TestCase):
    def test_board_files_override_common_and_preserve_other_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            common, board, result = (root / name for name in ('common', 'board', 'result'))
            (common / 'lib').mkdir(parents=True)
            (board / 'lib').mkdir(parents=True)
            (common / 'lib' / 'shared.txt').write_bytes(b'common')
            (common / 'lib' / 'kept.bin').write_bytes(b'\0\xff')
            (board / 'lib' / 'shared.txt').write_bytes(b'board')
            stage_files((common, board), result)
            self.assertEqual((result / 'lib' / 'shared.txt').read_bytes(), b'board')
            self.assertEqual((result / 'lib' / 'kept.bin').read_bytes(), b'\0\xff')
            (board / 'link').symlink_to(common / 'lib')
            with self.assertRaisesRegex(ValueError, 'symbolic links'):
                stage_files((board,), root / 'second')

    def test_partition_must_be_unencrypted_ffat(self):
        def entry(kind=1, subtype=0x81, flags=0):
            return struct.pack('<HBBII16sI', 0x50AA, kind, subtype, 0x810000, 0x7F0000, b'ffat', flags)
        self.assertEqual(find_ffat(entry()), (0x810000, 0x7F0000))
        for table in (b'', entry(flags=1), entry(subtype=2), entry() + entry()):
            with self.assertRaises(ValueError):
                find_ffat(table)

    @unittest.skipUnless(all(shutil.which(tool) for tool in ('mkfs.fat', 'mcopy', 'mtype', 'fsck.fat')),
                         'dosfstools and mtools required')
    def test_image_contains_shared_and_board_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'partition_table').mkdir()
            (root / 'partition_table' / 'partition-table.bin').write_bytes(
                struct.pack('<HBBII16sI', 0x50AA, 1, 0x81, 0x810000, 0x7F0000, b'ffat', 0))
            (root / 'CMakeCache.txt').write_text('MICROPY_BOARD:UNINITIALIZED=LABPLUS_LEDONG_MAX_S31\n')
            (root / 'sdkconfig').write_text('CONFIG_FATFS_SECTOR_512=y\nCONFIG_FATFS_LFN_HEAP=y\n')
            image = root / 'ffat.bin'
            self.assertEqual(build_image('LABPLUS_LEDONG_MAX_S31', root, image), (0x810000, 0x7F0000))
            subprocess.run(['fsck.fat', '-n', str(image)], check=True, capture_output=True)
            for name, expected in (('hello.py', b'ESP-VISION'), ('uuid.py', b'from mpython import uuid')):
                content = subprocess.check_output(['mtype', '-i', str(image), '::/examples/' + name])
                self.assertIn(expected, content)


if __name__ == '__main__':
    unittest.main()
