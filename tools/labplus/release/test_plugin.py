# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Exercise a local Codex profile, loopback registry, checksum rejection and rollback."""
import argparse
import functools
import http.server
import json
import os
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

import plugin


def main(runtime):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        home = root / 'state'
        profile = root / 'codex'
        profile.mkdir()
        env = dict(os.environ, LABPLUS_HOME=str(home), CODEX_HOME=str(profile),
                   npm_config_cache=str(root / 'cache'), npm_config_audit='false', npm_config_fund='false')

        def run(*cmd, expect_failure=False):
            result = subprocess.run(cmd, cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    encoding='utf8', timeout=90)
            if bool(result.returncode) != expect_failure:
                raise RuntimeError(result.stdout + result.stderr)
            return result.stderr if expect_failure else result.stdout

        def installed():
            rows = json.loads(run('codex', 'plugin', 'list', '--json'))['installed']
            return [item['version'] for item in rows if item['enabled'] and item['pluginId'] == 'labplus@labplus']

        public = root / 'web'
        stage = public / 'plugin'
        plugin.pack(runtime, stage)
        meta = json.loads((stage / 'latest.json').read_bytes())
        shutil.copytree(plugin.SOURCE, root / 'fixture')
        plugin.SOURCE = root / 'fixture'
        manifest = plugin.SOURCE / 'package.json'
        package = json.loads(manifest.read_bytes())
        package['version'] = '99.99.99'
        manifest.write_text(json.dumps(package), encoding='utf8')
        plugin.pack(runtime, root / 'new')
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(public))
        with http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                url = 'http://127.0.0.1:' + str(server.server_port)
                npx = shutil.which('npx.cmd') or 'npx'
                run(npx, '-y', '--ignore-scripts', url + '/plugin/' + meta['file'],
                    'install', 'codex', '--base-url', url)
                assert installed() == [meta['version']]
                state = json.loads((home / 'codex/active.json').read_bytes())
                first = Path(state['current']['dir'])
                entry = first / 'bin/labplus.mjs'
                assert 'firmware check' in run('node', first / 'device.mjs', '--help')
                assert not (first / 'skills/labplus-knowledge-maintainer').exists()
                run('node', entry, 'install', 'workbuddy', '--base-url', url)
                run('node', entry, 'install', 'claude', '--base-url', url, '--dry-run')
                run('node', entry, 'install', 'claude', '--base-url', 'http://site.invalid', expect_failure=True)
                shutil.copytree(root / 'new', stage, dirs_exist_ok=True)
                latest = stage / 'latest.json'
                valid = latest.read_bytes()
                broken = json.loads(valid)
                broken['sha256'] = '0' * 64
                latest.write_text(json.dumps(broken), encoding='utf8')
                assert 'checksum mismatch' in run('node', entry, 'update', 'codex', expect_failure=True)
                assert installed() == [meta['version']]
                latest.write_bytes(valid)
                run('node', entry, 'update', 'codex')
                assert installed() == ['99.99.99']
                run('node', entry, 'rollback', 'codex')
                assert installed() == [meta['version']]
                run('node', entry, 'uninstall', 'codex')
                assert not installed()
                print('Isolated Codex installation, check, upgrade, rollback and uninstall passed')
            finally:
                server.shutdown()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runtime', type=Path)
    main(parser.parse_args().runtime.resolve())
