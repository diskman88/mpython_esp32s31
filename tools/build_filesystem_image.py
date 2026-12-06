#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Create a separate factory FAT image from shared and board-specific files."""

import argparse
import re
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def find_ffat(table):
    entries = []
    for offset in range(0, len(table) - 31, 32):
        magic, kind, subtype, address, size, label, flags = struct.unpack_from('<HBBII16sI', table, offset)
        if magic != 0x50AA:
            break
        if label.rstrip(b'\0') == b'ffat':
            entries.append((kind, subtype, address, size, flags))
    if len(entries) != 1:
        raise ValueError('partition table must contain exactly one ffat partition')
    kind, subtype, address, size, flags = entries[0]
    if (kind, subtype, flags) != (1, 0x81, 0) or not size or size % 4096:
        raise ValueError('ffat must be an unencrypted, 4096-byte-aligned FAT data partition')
    return address, size


def stage_files(sources, destination):
    destination.mkdir(parents=True, exist_ok=True)
    for source in sources:
        if not source.exists():
            continue
        if source.is_symlink() or not source.is_dir():
            raise ValueError('source must be a directory: {}'.format(source))
        for path in sorted(source.rglob('*')):
            if path.is_symlink():
                raise ValueError('symbolic links are not supported: {}'.format(path))
            target = destination / path.relative_to(source)
            if path.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            elif path.is_file():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target)
            else:
                raise ValueError('unsupported filesystem entry: {}'.format(path))


def build_image(board, build_dir, output):
    if not re.fullmatch(r'[A-Za-z0-9_]+', board) or not (ROOT / 'boards' / board / 'port').is_dir():
        raise ValueError('unknown board: {}'.format(board))
    cache = (build_dir / 'CMakeCache.txt').read_text(encoding='utf-8')
    match = re.search(r'^MICROPY_BOARD:[^=]+=(.+)$', cache, re.MULTILINE)
    if not match or match.group(1).strip() != board:
        raise ValueError('build directory does not belong to board {}'.format(board))
    config = (build_dir / 'sdkconfig').read_text(encoding='utf-8')
    if 'CONFIG_FATFS_SECTOR_512=y' not in config or 'CONFIG_FATFS_LFN_NONE=y' in config:
        raise ValueError('image generation requires 512-byte sectors and long filename support')
    address, size = find_ffat((build_dir / 'partition_table' / 'partition-table.bin').read_bytes())
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='esp-vision-filesystem-') as tmp:
        staging = Path(tmp) / 'staging'
        image = Path(tmp) / 'ffat.bin'
        stage_files((ROOT / 'filesystem/common', ROOT / 'boards' / board / 'filesystem'), staging)
        with image.open('wb') as stream:
            stream.truncate(size)
        subprocess.run(['mkfs.fat', '-S', '512', '-f', '2', '-n', 'ESP_FLASH', str(image)], check=True)
        for entry in sorted(staging.iterdir()):
            subprocess.run(['mcopy', '-s', '-i', str(image), str(entry), '::/'], check=True)
        if image.stat().st_size != size:
            raise ValueError('generated image size does not match ffat partition')
        shutil.copyfile(image, output)
    return address, size


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--board', required=True)
    parser.add_argument('--build-dir', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    address, size = build_image(args.board, args.build_dir.resolve(), args.output)
    print('FAT image: {} (offset 0x{:x}, size 0x{:x})'.format(args.output, address, size))
    print('Writing this image replaces the entire ffat partition and its files.')


if __name__ == '__main__':
    main()
