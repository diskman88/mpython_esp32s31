# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0
"""Capture an application and its knowledge while the IDF build tree is available."""
import argparse
from pathlib import Path
import shutil
import sys
import tempfile

from build import firmware, run


def prepare(build, dest):
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        board, version, _ = firmware(build.resolve(), root)
        if dest.name != board:
            raise ValueError(f'Expected output directory named {board}')
        run(sys.executable, '-B', 'tools/ci/mcp/labplus/build.py', '--firmware-build', build.resolve(),
            '--version', version, '--out', root / 'wiki')
        snapshot = root / 'wiki/labplus.json'
        run(sys.executable, '-B', 'tools/ci/mcp/labplus/quality.py', snapshot)
        dest.mkdir(parents=True)
        shutil.copyfile(snapshot, dest / 'labplus.json')
        shutil.copyfile(root / 'firmware/catalog.json', dest / 'catalog.json')
        shutil.copyfile(build / 'esp-vision.bin', dest / 'esp-vision.bin')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build', type=Path)
    parser.add_argument('dest', type=Path)
    args = parser.parse_args()
    prepare(args.build, args.dest)
