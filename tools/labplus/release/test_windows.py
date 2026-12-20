# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Exercise Windows setup in disposable profiles without Node/npm on PATH."""
import argparse
import functools
import http.server
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading

import plugin


def exercise(runtime, portable):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / 'Windows 用户'
        profile = root / 'WorkBuddy'
        home = root / 'Labplus'
        public = root / 'web'
        stage = public / 'plugin'
        profile.mkdir(parents=True)
        system = Path(os.environ['SystemRoot']) / 'System32'
        codex = Path(shutil.which('codex.exe')).parent
        env = dict(os.environ, LABPLUS_HOME=str(home), LABPLUS_WORKBUDDY_HOME=str(profile),
                   CODEX_HOME=str(root / 'codex'), PATH=os.pathsep.join([str(system), str(codex)]))
        for program in ['node.exe', 'npm.cmd', 'npx.cmd']:
            assert not shutil.which(program, path=env['PATH'])
        Path(env['CODEX_HOME']).mkdir()
        config = profile / 'mcp.json'
        other = {'mcpServers': {'other': {'type': 'stdio', 'command': 'other'}}, 'note': '保留'}
        config.write_text(json.dumps(other), encoding='utf8')
        skill = profile / 'skills/labplus-development/SKILL.md'
        state = home / 'workbuddy/active.json'
        plugin.pack(runtime, stage)
        meta = json.loads((stage / 'latest.json').read_bytes())
        old = plugin.SOURCE
        plugin.SOURCE = shutil.copytree(old, root / 'fixture')
        try:
            package = plugin.SOURCE / 'package.json'
            manifest = json.loads(package.read_bytes())
            manifest['version'] = '99.99.99'
            package.write_text(json.dumps(manifest), encoding='utf8')
            plugin.pack(runtime, root / 'update')
        finally:
            plugin.SOURCE = old
        if portable:
            arch = 'win-arm64' if 'ARM64' in (env.get('PROCESSOR_ARCHITEW6432') or env['PROCESSOR_ARCHITECTURE']) else 'win-x64'
            target = home / 'runtime/v24.24.0' / arch / 'node.exe'
            target.parent.mkdir(parents=True)
            shutil.copyfile(portable, target)
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(public))
        with http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            url = 'http://127.0.0.1:' + str(server.server_port)

            def run(*cmd, error=False):
                result = subprocess.run(cmd, cwd=root, env=env, capture_output=True, timeout=180)
                out = (result.stdout + result.stderr).decode('utf8', errors='replace')
                if bool(result.returncode) != error:
                    raise RuntimeError(out)
                return out if error else result.stdout.decode('utf8', errors='replace')

            def setup(action, client='workbuddy', error=False, origin=url):
                return run(system / 'WindowsPowerShell/v1.0/powershell.exe', '-NoProfile', '-NonInteractive',
                           '-ExecutionPolicy', 'RemoteSigned', '-File', Path(__file__).with_name('install.ps1').resolve(),
                           '-Client', client, '-Action', action, '-BaseUrl', origin, error=error)

            try:
                assert 'HTTPS' in setup('install', origin='http://example.org', error=True)
                latest = stage / 'latest.json'
                latest.write_text(json.dumps(dict(meta, sha256='0' * 64)), encoding='utf8')
                failure = setup('install', error=True)
                assert 'Checksum mismatch' in failure, failure
                assert not state.exists() and not skill.exists() and json.loads(config.read_bytes()) == other
                latest.write_text(json.dumps(meta), encoding='utf8')
                setup('install')
                initial = state.read_bytes()
                first = json.loads(initial)['current']
                assert first['version'] == meta['version'] and first['runtime'] in skill.read_text('utf8')
                assert json.loads(config.read_bytes())['mcpServers']['labplus-knowledge']['url'] == url + '/mcp'
                assert 'firmware check' in run(first['runtime'], Path(first['dir']) / 'device.mjs', '--help')
                setup('install')
                assert initial == state.read_bytes()
                shutil.copytree(root / 'update', stage, dirs_exist_ok=True)
                setup('update')
                assert json.loads(state.read_bytes())['current']['version'] == '99.99.99'
                setup('rollback')
                assert json.loads(state.read_bytes())['current']['dir'] == first['dir']
                saved = skill.read_bytes()
                skill.write_bytes(saved + b'custom')
                assert 'modified' in setup('uninstall', error=True)
                assert skill.read_bytes() == saved + b'custom'
                skill.write_bytes(saved)
                setup('uninstall')
                assert not skill.exists() and json.loads(config.read_bytes()) == other
                setup('install', 'codex')
                installed = json.loads(run('codex.exe', 'plugin', 'list', '--json'))['installed']
                assert any(item['pluginId'] == 'labplus@labplus' and item['enabled'] for item in installed)
                setup('uninstall', 'codex')
                installed = json.loads(run('codex.exe', 'plugin', 'list', '--json'))['installed']
                assert not any(item['pluginId'] == 'labplus@labplus' for item in installed)
                assert not list(home.glob('setup-*'))
                print('Windows WorkBuddy files, CLI, upgrade, rollback, cleanup and Codex registration passed')
            finally:
                server.shutdown()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runtime', type=Path)
    parser.add_argument('--portable', type=Path, help='Use cached official node.exe instead of testing the network download')
    args = parser.parse_args()
    exercise(args.runtime, args.portable)
