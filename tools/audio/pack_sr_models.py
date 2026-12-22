#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Pack the ESP-SR 2.6.0 Chinese command and Hi ESP wake models for Ledong Max S31 and Z20."""

import argparse
import hashlib
import struct
from pathlib import Path

EXPECTED_SHA256 = 'cec384f85be3ca16af108b4a69596b048fec3d548e17da9cf2a0df633963b5c9'
MODEL_DIRS = (
    ('mn7_cn', 'multinet_model/mn7_cn'),
    ('wn9_hiesp', 'wakenet_model/wn9_hiesp'),
    ('fst', 'multinet_model/fst'),
)


def pack(component_dir):
    models = []
    for name, relative in MODEL_DIRS:
        directory = component_dir / 'model' / relative
        entries = [(item.name, item.read_bytes()) for item in sorted(directory.iterdir()) if item.is_file()]
        if not entries or any(len(filename.encode('ascii')) >= 32 for filename, _ in entries):
            raise ValueError('invalid ESP-SR model files')
        models.append((name, entries))
    offset = 4 + sum(36 + 40 * len(entries) for _, entries in models)
    header = bytearray(struct.pack('<I', len(models)))
    payload = bytearray()
    for name, entries in models:
        header.extend(struct.pack('<32sI', name.encode('ascii'), len(entries)))
        for filename, data in entries:
            header.extend(struct.pack('<32sII', filename.encode('ascii'), offset + len(payload), len(data)))
            payload.extend(data)
    result = bytes(header + payload)
    if hashlib.sha256(result).hexdigest() != EXPECTED_SHA256:
        raise ValueError('models do not match ESP-SR 2.6.0')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('component_dir', type=Path, help='ESP-SR 2.6.0 component directory')
    parser.add_argument('output', type=Path, help='new output file; existing files are never replaced')
    args = parser.parse_args()
    data = pack(args.component_dir)
    with args.output.open('xb') as stream:
        stream.write(data)
    print(f'Wrote {len(data)} bytes to {args.output} (SHA-256 {EXPECTED_SHA256})')


if __name__ == '__main__':
    main()
