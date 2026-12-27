# SPDX-FileCopyrightText: 2026 Labplus
# SPDX-License-Identifier: Apache-2.0
"""Audit a filtered Labplus snapshot without executing any lesson or device code."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re


def digest(value):
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(data.encode()).hexdigest()


def read_pack(path):
    pack = json.loads(path.read_bytes())
    if pack['schemaVersion'] != 1 or not pack['boards'] or pack['snapshotVersion'] != digest(
            {k: v for k, v in pack.items() if k != 'snapshotVersion'}):
        raise ValueError(f'Invalid knowledge snapshot: {path}')
    return pack


def calls(code):
    """Resolve direct imports and aliases. Do not guess an arbitrary receiver's type."""
    tree = ast.parse(code)
    aliases = {}
    optional = {}
    for block in ast.walk(tree):
        if isinstance(block, ast.Try) and any(getattr(h.type, 'id', '') == 'ImportError' for h in block.handlers):
            imports = {a.name for n in block.body if isinstance(n, ast.Import) for a in n.names}
            for branch in block.orelse:
                for call in ast.walk(branch):
                    if isinstance(call, ast.Call):
                        optional[call] = imports
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                root = a.name.split('.')[0]
                aliases[a.asname or root] = a.name if a.asname else root
        if isinstance(node, ast.ImportFrom) and node.module and not node.level:
            for a in node.names:
                aliases[a.asname or a.name] = node.module + '.' + a.name
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        obj, tail = node.func, []
        while isinstance(obj, ast.Attribute):
            tail.insert(0, obj.attr)
            obj = obj.value
        if isinstance(obj, ast.Name) and obj.id in aliases:
            yield '.'.join([aliases[obj.id], *tail]), node.lineno, aliases[obj.id] in optional.get(node, ())


def audit(board):
    api = {s['id'] for group in board['modules'].values() for s in group}
    inv = board.get('inventory', {})
    compiled = inv.get('modules', {})
    actual = {m + '.' + key for m, data in compiled.items() if not data.get('unresolvedImports')
              for key in data['symbols']}
    # ImageIO is documented in its own chapter in the source preview.
    api.update('image.' + k.split('.', 1)[1] for k in list(api) if k.startswith('imageio.ImageIO'))
    caps = set(board['capabilities'])
    lessons = {e['id'] for e in board['examples']}
    concepts = {(g['id'], g['lang']) for g in board['guides']}
    issues, references = [], {}

    def issue(source, reason, subject, line=None, level='error'):
        issues.append(dict(source=source, reason=reason, subject=subject, line=line, level=level))

    if len(lessons) != len(board['examples']):
        issue('examples', 'duplicate-id', board['id'])
    if board['capabilityBasis'] == 'build':
        # Reference-only entries have already been filtered out of the public
        # API. Keep them visible to reviewers without advertising them to users.
        for name in sorted(inv.get('referenceOnly', {})):
            issue('inventory', 'reference-only', name, level='warning')
        for mod, meta in compiled.items():
            for dep in meta.get('unresolvedImports', []):
                issue(mod, 'unresolved-import', dep, level='warning')
        if not compiled or inv.get('board') != board['id'] or inv.get('profile') != board['profile']:
            issue('inventory', 'wrong-build', board['id'])
        for key in sorted(api - actual):
            issue('api', 'missing-in-build', key)
    for group in board['modules'].values():
        for symbol in group:
            for cap in sorted(set(symbol.get('requires', {}).get('capabilities', [])) - caps):
                issue(symbol['id'], 'missing-capability', cap)
    for entry in board['programmingGuide']:
        if 'example' in entry and entry['example'] not in lessons:
            issue(entry['topic'], 'unknown-example', entry['example'])
        if 'concept' in entry and any((entry['concept'], lang) not in concepts for lang in ('zh_CN', 'en')):
            issue(entry['topic'], 'missing-translation', entry['concept'])
    for guide in board['guides']:
        for ref in re.findall(r'\]\(example:([\w-]+)\)', guide['body']):
            if ref not in lessons:
                issue(guide['id'], 'unknown-example', ref)
    for lesson in board['examples']:
        key, req = lesson['id'], lesson['requires']
        for cap in sorted(set(req.get('capabilities', [])) - caps):
            issue(key, 'missing-capability', cap)
        if req.get('anyCapabilities') and caps.isdisjoint(req['anyCapabilities']):
            issue(key, 'missing-alternative', ', '.join(req['anyCapabilities']))
        for field, value in [('boards', board['id']), ('targets', board['target']), ('profiles', board['profile'])]:
            if req.get(field) and value not in req[field]:
                issue(key, 'wrong-' + field, value)
        if board['id'] in req.get('excludeBoards', []):
            issue(key, 'excluded-board', board['id'])
        for name in lesson['modules']:
            if name in board['hiddenModules'] or (compiled and name not in compiled):
                issue(key, 'unavailable-module', name)
        for name in sorted(set(req.get('symbols', [])) - api - actual):
            if compiled or name.split('.')[0] in board['modules']:
                issue(key, 'missing-required-api', name)
        try:
            used = list(calls(lesson['code']))
        except SyntaxError as exc:
            issue(key, 'syntax', exc.msg, exc.lineno)
            continue
        references[key] = sorted({path for path, _, _ in used})
        for path, line, guarded in used:
            mod = path.split('.')[0]
            public = re.sub(r'^lpui\.[a-z]+\.', 'lpui.', path)
            if guarded and mod not in lesson['modules']:
                continue
            if mod in board['hiddenModules']:
                issue(key, 'hidden-module', path, line)
            elif public not in api and (mod in board['modules'] or (mod in compiled and path not in actual)):
                issue(key, 'unknown-call', path, line)
    return dict(board=board['id'], profile=board['profile'], references=references, issues=issues)


def check(pack):
    reports = [audit(b) for b in pack['boards']]
    for report in reports:
        for i in report['issues']:
            print(i['level'], report['board'], i['source'], i['line'] or '-', i['reason'], i['subject'])
    return reports


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot', type=Path)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    reports = check(read_pack(args.snapshot))
    if args.out:
        args.out.write_text(json.dumps(reports, indent=2, ensure_ascii=False) + '\n', encoding='utf8')
    if any(i['level'] == 'error' for r in reports for i in r['issues']):
        raise SystemExit(1)
    print('Checked', sum(len(r['references']) for r in reports), 'board examples')
