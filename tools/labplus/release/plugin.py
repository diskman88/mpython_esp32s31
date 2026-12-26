# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Assemble a self-contained, private npm tarball from an audited ESP-VISION CLI release."""
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / 'host/labplus-plugin'


def pack(runtime, dest):
    dest.mkdir(parents=True)
    runtime = runtime.resolve(strict=True)
    descriptor = json.loads((runtime / 'plugin.json').read_bytes())
    if (descriptor['name'], descriptor['version']) != ('esp-vision', '0.2.0'):
        raise ValueError('Use the reviewed ESP-VISION 0.2.0 plugin directory')
    if b"ROM_HANDOFF_UNAVAILABLE" not in (runtime / "cli/device-cli.mjs").read_bytes():
        raise ValueError("Build the local S3-aware CLI with build_runtime.py first")
    meta = json.loads((SOURCE / 'package.json').read_bytes())
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp)
        for directory, names in [(SOURCE, ['package.json', 'bin/labplus.mjs', 'bin/workbuddy.mjs',
                                           'skills/labplus-development/SKILL.md',
                                           'skills/labplus-development/agents/openai.yaml']),
                                 (runtime, ['LICENSE', 'DEVICE_CORE_NOTICE.md', 'THIRD_PARTY_NOTICES.md',
                                            'cli/device-cli.mjs'])]:
            for name in names:
                (stage / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(directory / name, stage / name)
        for folder in ['cli/native', 'cli/licenses']:
            shutil.copytree(runtime / folder, stage / folder, symlinks=True)
        if any(p.is_symlink() for p in stage.rglob('*')):
            raise ValueError('Unexpected symbolic link')
        subprocess.run(['node', 'cli/device-cli.mjs', '--help'], cwd=stage, stdout=subprocess.DEVNULL, check=True)
        subprocess.run([shutil.which('npm') or 'npm.cmd', 'pack', '--ignore-scripts', '--offline',
                        '--pack-destination', str(dest.resolve()), '--silent'], cwd=stage, check=True)
        archive = dest / f'labplus-plugin-{meta["version"]}.tgz'
        with tarfile.open(archive) as tar:
            if set(tar.getnames()) != {'package/' + p.relative_to(stage).as_posix()
                                      for p in stage.rglob('*') if p.is_file()}:
                raise ValueError('Missing or unexpected plugin payload')
        info = dict(name=meta['name'], version=meta['version'], file=archive.name, bytes=archive.stat().st_size,
                    sha256=hashlib.sha256(archive.read_bytes()).hexdigest())
        (dest / 'latest.json').write_text(json.dumps(info, indent=2) + '\n', encoding='utf8')


if __name__ == '__main__':
    pack(Path(sys.argv[1]), Path(sys.argv[2]))
