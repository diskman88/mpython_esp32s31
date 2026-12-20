# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Create an offline deployment archive for one validated Ledong Max application."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

from plugin import ROOT, pack

BOARD = 'LABPLUS_LEDONG_MAX_S31'
TABLE = '1c831e4f9c532e65734ef82da1e2f52004b7dde0b2de34c9c3000240a40dacb7'
HERE = Path(__file__).resolve().parent


def run(*cmd):
    subprocess.run(cmd, cwd=ROOT, check=True)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def windows_setup(public):
    folder = public / 'install'
    folder.mkdir()
    script = folder / 'install.ps1'
    script.write_bytes((HERE / script.name).read_bytes().replace(b'\r\n', b'\n'))
    page = (HERE / 'install.html').read_text(encoding='utf8')
    (folder / 'index.html').write_bytes(page.replace('@SCRIPT_SHA256@', digest(script)).encode())


def firmware(build, public):
    table = build / 'partition_table/partition-table.bin'
    app = build / 'esp-vision.bin'
    manifest = json.loads((build / 'flasher_args.json').read_bytes())
    version = json.loads((build / 'project_description.json').read_bytes())['project_version']
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._-]{0,30}', version):
        raise ValueError('Invalid application version')
    if (not re.search(r'^MICROPY_BOARD:\w+=' + BOARD + '$', (build / 'CMakeCache.txt').read_text('utf8'), re.M)
            or manifest['extra_esptool_args']['chip'] != 'esp32s31' or manifest['app']['file'] != app.name
            or manifest['app']['offset'] != '0x10000' or manifest['app']['encrypted'] != 'false'
            or manifest['partition-table']['offset'] != '0x8000' or digest(table) != TABLE
            or app.stat().st_size > 0x87d000 or app.read_bytes()[:1] != b'\xe9'):
        raise ValueError('Not the qualified Ledong Max S31 application and layout')
    target = public / 'firmware' / BOARD / version / app.name
    payload = app.read_bytes()
    for path in (ROOT, Path.home(), build):
        if any(name.encode() in payload for name in (str(path), path.as_posix())):
            raise ValueError('Rebuild with local file paths removed before packaging')
    target.parent.mkdir(parents=True)
    shutil.copyfile(app, target)
    image = dict(url='https://labplus.invalid/' + target.relative_to(public).as_posix(), chipFamily=0x3231,
                 chipRevision=0, offset=0x10000, partitionSize=0x87d000, evMuxVersion=4,
                 bytes=app.stat().st_size, sha256=digest(app),
                 partitionTable=dict(offset=0x8000, bytes=table.stat().st_size, sha256=TABLE))
    catalog = dict(schemaVersion=1, releases=[dict(board=BOARD, version=version, image=image)])
    path = public / 'firmware/catalog.json'
    path.write_text(json.dumps(catalog, indent=2) + '\n', encoding='utf8')
    return version, image['sha256']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build', type=Path)
    parser.add_argument('runtime', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    if out.is_relative_to(ROOT):
        parser.error('Use a new output outside the checkout')
    out.mkdir(parents=True)
    tree = out / 'release'
    public = tree / 'public'
    version, app_hash = firmware(args.build.resolve(), public)
    wiki = public / 'wiki'
    run(sys.executable, '-B', 'tools/ci/mcp/labplus/build.py', '--version', version,
        '--firmware-build', args.build.resolve(), '--out', wiki)
    snapshot = wiki / 'labplus.json'
    data = json.loads(snapshot.read_bytes())
    board, = data['boards']
    if (board['id'] != BOARD or board['inventory']['appSha256'] != app_hash
            or data['firmwareVersion'] != version or board['capabilityBasis'] != 'build'):
        raise ValueError('Firmware and knowledge snapshot mismatch')
    run('node', 'host/knowledge-mcp/scripts/check-labplus.mjs', snapshot)
    run(sys.executable, '-B', 'tools/ci/mcp/labplus/manual.py', '--folder', wiki / BOARD / 'standard',
        '--out', public / 'docs')
    backend = tree / 'private/mcp'
    run('node', 'host/knowledge-mcp/scripts/bundle-labplus.mjs', backend)
    shutil.copyfile(snapshot, backend / 'labplus.json')
    pack(args.runtime, public / 'plugin')
    windows_setup(public)
    run('node', args.runtime.resolve() / 'cli/device-cli.mjs', 'firmware', 'check', '--board', BOARD,
        '--current-version', 'previous', '--version', version, '--catalog', public / 'firmware/catalog.json',
        '--mode', 'update', '--json')
    for name in ['deploy.sh', 'retain.mjs', 'nginx.conf.in', 'labplus.service', 'README.md',
                 'panel.sh', 'panel-nginx.conf', 'BAOTA.md']:
        (tree / name).write_bytes((HERE / name).read_bytes().replace(b'\r\n', b'\n'))
    (tree / 'SHA256SUMS').write_bytes(''.join(
        digest(p) + '  ' + p.relative_to(tree).as_posix() + '\n'
        for p in sorted(tree.rglob('*')) if p.is_file()).encode())
    plugin_version = json.loads((public / 'plugin/latest.json').read_bytes())['version']
    archive = out / f'ledong-max-{version}-{data["snapshotVersion"][:8]}-plugin-{plugin_version}.tar.gz'
    with tarfile.open(archive, 'w:gz') as tar:
        tar.add(tree, arcname='release')
    archive.with_suffix('.gz.sha256').write_bytes((digest(archive) + '  ' + archive.name + '\n').encode())
    print(archive, digest(archive))


if __name__ == '__main__':
    main()
