# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Create an offline deployment archive for validated Labplus applications."""
import argparse
import hashlib
from html import escape
import json
import re
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

from assets import stage
from plugin import ROOT, pack

# chip name, IDF image ID, Device Core family, application capacity, partition digest
LAYOUTS = {
    'LABPLUS_LEDONG_V2_S3': ('esp32s3', 9, 0x3253, 0x6ab000,
                               '598363561990006f45673c813db02fc505d3eeeccb1dc6ca561632076fa6c079'),
    'LABPLUS_MPYTHON_V3_S3': ('esp32s3', 9, 0x3253, 0x693000,
                               'f409a58d987248a949e2d7761e74ff2a4c4fa4f955cc9f820677c59c4d9da88d'),
    'LABPLUS_Z20': ('esp32s3', 9, 0x3253, 0x693000,
                    'f409a58d987248a949e2d7761e74ff2a4c4fa4f955cc9f820677c59c4d9da88d'),
    'LABPLUS_LEDONG_MAX_S31': ('esp32s31', 0x20, 0x3231, 0x87d000,
                               '1c831e4f9c532e65734ef82da1e2f52004b7dde0b2de34c9c3000240a40dacb7'),
}
HERE = Path(__file__).resolve().parent


def firmware_prefix(board):
    return {
        'LABPLUS_MPYTHON_V3_S3': 'labplus_mpython_v3',
        'LABPLUS_LEDONG_V2_S3': 'labplus_ledong_v2',
    }.get(board, board.lower())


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
    board, = re.findall(r'^MICROPY_BOARD:\w+=(\w+)$', (build / 'CMakeCache.txt').read_text('utf8'), re.M)
    if board not in LAYOUTS:
        raise ValueError('Unqualified board')
    chip, image_id, family, size, table_sha = LAYOUTS[board]
    payload = app.read_bytes()
    if (manifest['extra_esptool_args']['chip'] != chip or manifest['app']['file'] != app.name
            or manifest['app']['offset'] != '0x10000' or manifest['app']['encrypted'] != 'false'
            or manifest['partition-table']['offset'] != '0x8000' or digest(table) != table_sha
            or manifest['flash_settings']['flash_size'] != '16MB'
            or len(payload) > size or payload[:1] != b'\xe9'
            or int.from_bytes(payload[12:14], 'little') != image_id
            or board.encode() + b'\0' not in payload or version.encode() + b'\0' not in payload):
        raise ValueError('Board, version, application or partition layout mismatch')
    sha = hashlib.sha256(payload).hexdigest()
    filename = f'{firmware_prefix(board)}-{version}-{chip}-16MB-app-{sha[:12]}.bin'
    target = public / 'firmware' / board / version / filename
    for path in (ROOT, Path.home(), build):
        if any(name.encode() in payload for name in (str(path), path.as_posix())):
            raise ValueError('Rebuild with local file paths removed before packaging')
    target.parent.mkdir(parents=True)
    target.write_bytes(payload)
    image = dict(url='https://labplus.invalid/' + target.relative_to(public).as_posix(), chipFamily=family,
                 offset=0x10000, partitionSize=size, evMuxVersion=4,
                 bytes=app.stat().st_size, sha256=sha,
                 partitionTable=dict(offset=0x8000, bytes=table.stat().st_size, sha256=table_sha))
    if chip == 'esp32s3':
        image.update(chipRevisionMin=int.from_bytes(payload[15:17], 'little'),
                     chipRevisionMax=int.from_bytes(payload[17:19], 'little'))
    else:
        image.update(chipRevision=0)
    catalog = dict(schemaVersion=1, releases=[dict(board=board, version=version, image=image)])
    path = public / 'firmware/catalog.json'
    path.write_text(json.dumps(catalog, indent=2) + '\n', encoding='utf8')
    return board, version, sha


def reuse_plugin(source, runtime, dest):
    meta = json.loads((source / 'latest.json').read_bytes())
    expected = json.loads((ROOT / 'host/labplus-plugin/package.json').read_bytes())
    if (meta['name'] != expected['name'] or meta['version'] != expected['version']
            or meta['file'] != f"labplus-plugin-{expected['version']}.tgz"):
        raise ValueError('Unexpected plugin')
    archive = source / meta['file']
    if digest(archive) != meta['sha256'] or archive.stat().st_size != meta['bytes']:
        raise ValueError('Plugin checksum mismatch')
    with tarfile.open(archive) as tar:
        if tar.extractfile('package/cli/device-cli.mjs').read() != (runtime / 'cli/device-cli.mjs').read_bytes():
            raise ValueError('Plugin CLI differs from the checked runtime')
    dest.mkdir()
    shutil.copyfile(archive, dest / archive.name)
    shutil.copyfile(source / 'latest.json', dest / 'latest.json')


def companion(source, public, backend, boards, *, commit=None):
    """Re-index a previously published application without changing its bytes or API inventory."""
    catalog = public / 'firmware/catalog.json'
    releases = json.loads(catalog.read_bytes())
    entry, = json.loads((source / 'catalog.json').read_bytes())['releases']
    board, version, image = entry['board'], entry['version'], entry['image']
    if board in boards or board not in LAYOUTS or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._-]{0,30}', version):
        raise ValueError('Expected another qualified board')
    chip, image_id, family, size, table_sha = LAYOUTS[board]
    app = source / 'esp-vision.bin'
    sha = digest(app)
    snapshot = source / 'labplus.json'
    data = json.loads(snapshot.read_bytes())
    spec, = data['boards']
    if commit and (data['sourceCommit'] != commit or source.name != board):
        raise ValueError('Prepared board or source commit mismatch')
    key = data.pop('snapshotVersion')
    canonical = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
    if (key != hashlib.sha256(canonical.encode()).hexdigest() or spec['id'] != board
            or spec['capabilityBasis'] != 'build' or spec['profile'] != 'standard'
            or spec['target'] != chip or spec['inventory']['appSha256'] != sha or data['firmwareVersion'] != version
            or image['sha256'] != sha or image['bytes'] != app.stat().st_size or image['bytes'] > size
            or image['partitionTable'] != dict(offset=0x8000, bytes=3072, sha256=table_sha)
            or image['partitionSize'] != size or image['chipFamily'] != family or image['offset'] != 0x10000
            or int.from_bytes(app.read_bytes()[12:14], 'little') != image_id):
        raise ValueError('Companion board, firmware or knowledge mismatch')
    name = f'{firmware_prefix(board)}-{version}-{chip}-16MB-app-{sha[:12]}.bin'
    target = public / 'firmware' / board / version / name
    target.parent.mkdir(parents=True)
    shutil.copyfile(app, target)
    if image['url'].endswith('/esp-vision.bin'):
        shutil.copyfile(app, target.with_name('esp-vision.bin'))
    image['url'] = 'https://labplus.invalid/' + target.relative_to(public).as_posix()
    releases['releases'].append(entry)
    catalog.write_text(json.dumps(releases, indent=2) + '\n', encoding='utf8')
    run(sys.executable, '-B', 'tools/ci/mcp/labplus/quality.py', snapshot)
    run('node', 'host/knowledge-mcp/scripts/check-labplus.mjs', snapshot)
    filename = f'history-{key}.json' if boards else 'labplus.json'
    shutil.copyfile(snapshot, backend / filename)
    if not boards:
        shutil.copyfile(snapshot, public / 'wiki/labplus.json')
    run(sys.executable, '-B', 'tools/ci/mcp/labplus/restore.py', snapshot, public / 'wiki')
    return board


def prepared_boards(folder, selection):
    available = {p.name: p for p in folder.resolve().glob('LABPLUS_*') if p.is_dir()}
    if not selection:
        return sorted(available.values())
    value = json.loads(selection.read_bytes())
    ids = value.get('boards')
    if (value.get('schemaVersion') != 1 or not isinstance(ids, list) or not ids
            or not all(isinstance(k, str) and k in available and k in LAYOUTS for k in ids)
            or len(set(ids)) != len(ids)):
        raise ValueError('Select unique boards with matching prepared inputs')
    return [available[k] for k in sorted(ids)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build', type=Path)
    parser.add_argument('runtime', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--selection', type=Path, help='Board selection exported by the review console')
    parser.add_argument('--baseline', type=Path, help='Previous release directory or labplus.json for review')
    parser.add_argument('--prepared', action='store_true', help='Read board directories produced by prepare.py')
    parser.add_argument('--plugin-files', type=Path)
    parser.add_argument('--companion', type=Path, action='append', default=[])
    parser.add_argument('--esp-sr', type=Path)
    parser.add_argument('--esp-dl', type=Path)
    parser.add_argument('--ffmpeg', default='ffmpeg')
    args = parser.parse_args()
    if args.selection and (not args.prepared or args.companion):
        parser.error('--selection requires --prepared without additional companions')
    out = args.out.resolve()
    if out.is_relative_to(ROOT):
        parser.error('Use a new output outside the checkout')
    out.mkdir(parents=True)
    tree = out / 'release'
    public = tree / 'public'
    wiki = public / 'wiki'
    backend = tree / 'private/mcp'
    run('node', 'host/knowledge-mcp/scripts/bundle-labplus.mjs', backend)
    if args.prepared:
        commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
        wiki.mkdir(parents=True)
        (public / 'firmware').mkdir()
        (public / 'firmware/catalog.json').write_text('{"schemaVersion":1,"releases":[]}', encoding='utf8')
        boards = []
        for source in prepared_boards(args.build, args.selection):
            boards.append(companion(source, public, backend, boards, commit=commit))
        if not boards:
            parser.error('No prepared Labplus boards')
        board_id = boards[0]
        data = json.loads((wiki / 'labplus.json').read_bytes())
        version = data['firmwareVersion']
    else:
        board_id, version, app_hash = firmware(args.build.resolve(), public)
        run(sys.executable, '-B', 'tools/ci/mcp/labplus/build.py', '--version', version,
            '--firmware-build', args.build.resolve(), '--out', wiki)
        snapshot = wiki / 'labplus.json'
        data = json.loads(snapshot.read_bytes())
        board, = data['boards']
        if (board['id'] != board_id or board['inventory']['appSha256'] != app_hash
                or data['firmwareVersion'] != version or board['capabilityBasis'] != 'build'):
            raise ValueError('Firmware and knowledge snapshot mismatch')
        run(sys.executable, '-B', 'tools/ci/mcp/labplus/quality.py', snapshot)
        run('node', 'host/knowledge-mcp/scripts/check-labplus.mjs', snapshot)
        shutil.copyfile(snapshot, backend / 'labplus.json')
        boards = [board_id]
    for source in args.companion:
        boards.append(companion(source.resolve(), public, backend, boards))
    for current in boards:
        run(sys.executable, '-B', 'tools/ci/mcp/labplus/manual.py', '--folder', wiki / current / 'standard',
            '--out', public / 'docs' / current)
    if args.esp_sr:
        stage(public / 'assets', args.esp_sr, args.esp_dl, args.ffmpeg)
    def label(key):
        record, = json.loads((wiki / key / 'standard/labplus.json').read_bytes())['boards']
        names = dict.fromkeys([record['name'], record.get('nameEn'), *record.get('aliases', []), key])
        return escape(' · '.join(filter(None, names)))

    links = ''.join(f'<section><h2>{label(key)}</h2><a href="../wiki/{key}/standard/index.html">产品与示例</a>'
                    f'<a href="../docs/{key}/index.html">编程手册</a></section>' for key in boards)
    if args.esp_sr:
        links += '<a href="../assets/catalog.json">音乐与模型目录</a>'
    for root in (wiki, public / 'docs'):
        (root / 'index.html').write_text((HERE / 'boards.html').read_text('utf8').replace('<!--BOARDS-->', links),
                                         encoding='utf8')
    if args.plugin_files:
        reuse_plugin(args.plugin_files, args.runtime, public / 'plugin')
    else:
        pack(args.runtime, public / 'plugin')
    windows_setup(public)
    for entry in json.loads((public / 'firmware/catalog.json').read_bytes())['releases']:
        run('node', args.runtime.resolve() / 'cli/device-cli.mjs', 'firmware', 'check', '--board', entry['board'],
        '--current-version', 'previous', '--version', entry['version'], '--catalog', public / 'firmware/catalog.json',
        '--mode', 'update', '--json')
    if args.esp_sr:
        run('node', 'host/knowledge-mcp/scripts/check-labplus-release.mjs', tree)
    for name in ['deploy.sh', 'approval.mjs', 'retain.mjs', 'nginx.conf.in', 'labplus.service', 'README.md',
                 'panel.sh', 'panel-nginx.conf', 'BAOTA.md']:
        (tree / name).write_bytes((HERE / name).read_bytes().replace(b'\r\n', b'\n'))
    (tree / 'SHA256SUMS').write_bytes(''.join(
        digest(p) + '  ' + p.relative_to(tree).as_posix() + '\n'
        for p in sorted(tree.rglob('*')) if p.is_file()).encode())
    run(sys.executable, '-B', 'tools/ci/mcp/labplus/review.py', tree, '--out', out / 'review.html',
        *(['--baseline', args.baseline.resolve()] if args.baseline else []))
    plugin_version = json.loads((public / 'plugin/latest.json').read_bytes())['version']
    prefix = 'labplus_multi' if len(boards) > 1 else firmware_prefix(board_id)
    # Distinguish service and deployment changes even for a single board.
    identifier = digest(tree / 'SHA256SUMS')
    archive = out / f'{prefix}-{version}-{identifier[:8]}-plugin-{plugin_version}.tar.gz'
    with tarfile.open(archive, 'w:gz') as tar:
        tar.add(tree, arcname='release')
    archive.with_suffix('.gz.sha256').write_bytes((digest(archive) + '  ' + archive.name + '\n').encode())
    print(archive, digest(archive))


if __name__ == '__main__':
    main()
