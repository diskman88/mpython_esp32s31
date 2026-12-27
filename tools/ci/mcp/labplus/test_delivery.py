# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0
"""Offline delivery contracts. These tests never run a lesson or install a service."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import quality
import review

RELEASE = Path(__file__).resolve().parents[3] / 'labplus/release'


def fixture():
    return dict(id='TEST', name='Test', profile='standard', target='esp32s3', capabilityBasis='source',
                features=[], capabilities=['display.lpui'], hiddenModules=['sensor'],
                modules={'lpui': [{'id': 'lpui.Screen'}, {'id': 'lpui.Table'}]},
                guides=[dict(id='intro', lang=lang, body='[Hello](example:demo)') for lang in ('zh_CN', 'en')],
                programmingGuide=[dict(topic='ui', concept='intro', example='demo')],
                examples=[dict(id='demo', title='</script>', requires={'capabilities': ['display.lpui']},
                               modules=['lpui'], code='import lpui as ui\nui.Screen()')])


class Delivery(unittest.TestCase):
    def test_aliases_and_unsupported_calls(self):
        board = fixture()
        lesson = board['examples'][0]
        lesson['code'] += '\nfrom lpui.table import Table as T\nT()'
        result = quality.audit(board)
        self.assertFalse(result['issues'])
        self.assertEqual(result['references']['demo'], ['lpui.Screen', 'lpui.table.Table'])
        lesson['code'] += '\nui.Unknown()\nimport sensor as cam\ncam.snapshot()'
        self.assertEqual({(i['reason'], i['line']) for i in quality.audit(board)['issues']},
                         {('unknown-call', 5), ('hidden-module', 7)})
        lesson['code'] = 'try:\n import sensor\nexcept ImportError:\n pass\nelse:\n sensor.snapshot()'
        self.assertFalse(quality.audit(board)['issues'])
        lesson['code'] += '\nsensor.snapshot()'
        self.assertEqual(quality.audit(board)['issues'][0]['reason'], 'hidden-module')

    def test_missing_evidence_and_broken_guide(self):
        board = fixture()
        board.update(capabilities=[], capabilityBasis='build')
        board['inventory'] = dict(board='TEST', profile='standard', modules={
            'lpui': dict(symbols={'Screen': {}})})
        board['guides'].pop()
        board['programmingGuide'][0]['example'] = 'absent'
        board['examples'][0]['requires']['symbols'] = ['lpui.missing']
        problems = {i['reason'] for i in quality.audit(board)['issues']}
        self.assertEqual(problems, {'missing-capability', 'missing-translation', 'unknown-example',
                                    'missing-in-build', 'missing-required-api'})

    def test_snapshot_tampering_and_html(self):
        with tempfile.TemporaryDirectory() as tmp:
            pack = dict(schemaVersion=1, firmwareVersion='test', boards=[fixture()])
            pack['snapshotVersion'] = quality.digest(pack)
            path = Path(tmp) / 'labplus.json'
            path.write_text(json.dumps(pack))
            output = path.with_suffix('.html')
            review.render(path, None, output)
            self.assertIn(r'\u003c/script>', output.read_text(encoding='utf8'))
            pack['boards'][0]['name'] = 'changed'
            path.write_text(json.dumps(pack))
            with self.assertRaises(ValueError):
                quality.read_pack(path)

    def test_isolated_templates(self):
        for env, folder, port in [('production', '/opt/labplus/', '8787'), ('staging', '/opt/labplus-staging/', '8788')]:
            result = subprocess.check_output(['bash', RELEASE / 'deploy.sh', 'render', env + '.example.org'],
                                             env=dict(os.environ, LABPLUS_ENV=env), text=True)
            self.assertIn('server_name ' + env + '.example.org;', result)
            self.assertIn('WorkingDirectory=' + folder + 'current/private/mcp', result)
            self.assertIn('Environment=PORT=' + port, result)
            self.assertEqual(result.count('proxy_pass http://127.0.0.1:' + port + ';'), 2)
            self.assertEqual(result.count('root '), result.count('root ' + folder + 'current/public;'))

    def test_receipt_requires_exact_staged_snapshot_and_all_examples(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            backend = base / 'private/mcp'
            backend.mkdir(parents=True)
            board = fixture()
            board.update(capabilityBasis='build', inventory={'appSha256': 'a' * 64})
            (backend / 'labplus.json').write_text(json.dumps(dict(boards=[board], snapshotVersion='test')))
            (base / 'SHA256SUMS').write_bytes(b'manifest')
            sha = hashlib.sha256(b'manifest').hexdigest()
            item = dict(snapshot='test', approved=['demo'])
            receipt = dict(schemaVersion=1, releaseId=sha, decision='approved', boards={'TEST/standard': item})

            def accepted(staged):
                (base / 'staged').write_text(staged)
                (base / 'approval.json').write_text(json.dumps(receipt))
                result = subprocess.run(['node', RELEASE / 'approval.mjs', base, base / 'approval.json', base / 'staged'],
                                        capture_output=True)
                return result.returncode == 0

            self.assertTrue(accepted(sha))
            self.assertFalse(accepted('other'))
            item['snapshot'] = 'old'
            self.assertFalse(accepted(sha))
            item.update(snapshot='test', approved=[])
            self.assertFalse(accepted(sha))
            item['approved'] = ['demo']
            (base / 'SHA256SUMS').write_bytes(b'changed')
            self.assertFalse(accepted(sha))


if __name__ == '__main__':
    unittest.main()
