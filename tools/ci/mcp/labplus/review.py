# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0
"""Build a self-contained operator console outside the public site."""
import argparse
import hashlib
import json
from pathlib import Path

from quality import audit, read_pack


def snapshots(source):
    if source.is_file():
        return [source]
    # Only the boards in this release, not historical entries retained on a server.
    return sorted((source / 'public/wiki').glob('LABPLUS_*/standard/labplus.json'))


def load(source):
    records = {}
    for path in snapshots(source):
        pack = read_pack(path)
        for b in pack['boards']:
            key = b['id'] + '/' + b['profile']
            if key in records:
                raise ValueError('Duplicate board/profile ' + key)
            records[key] = dict(name=b['name'], target=b['target'], version=pack['firmwareVersion'],
                                snapshot=pack['snapshotVersion'], basis=b['capabilityBasis'],
                                application=b.get('inventory', {}).get('appSha256'),
                                features=b['features'], reports=audit(b), examples=b['examples'],
                                api=[s for group in b['modules'].values() for s in group],
                                guides=b['programmingGuide'])
    if not records:
        raise ValueError('No Labplus snapshots')
    return records


def render(source, baseline, out):
    release_id = None
    if source.is_dir():
        release_id = hashlib.sha256((source / 'SHA256SUMS').read_bytes()).hexdigest()
        if out.resolve().is_relative_to(source.resolve()):
            raise ValueError('Keep the operator console outside the release')
    payload = dict(releaseId=release_id, boards=load(source), previous=load(baseline) if baseline else {})
    text = json.dumps(payload, ensure_ascii=False, separators=(',', ':'), allow_nan=False).replace('<', r'\u003c')
    page = Path(__file__).with_name('review.html').read_text(encoding='utf8')
    out.write_text(page.replace('<!--DATA-->', text), encoding='utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Unpacked release directory or labplus.json for preview')
    parser.add_argument('--baseline', type=Path, help='Previous unpacked release or labplus.json')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    render(args.source, args.baseline, args.out)
