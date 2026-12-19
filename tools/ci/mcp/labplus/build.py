# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Generate isolated board/profile knowledge and a portable offline Wiki."""
import argparse
import ast
import csv
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path, PurePosixPath

import jsonschema
import catalog
import inventory

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'docs'))
import board_model
import gen_api
import gen_mcp

KNOWLEDGE = ROOT / 'knowledge'
HERE = Path(__file__).resolve().parent


def read(path):
    return path.read_text(encoding='utf-8')


def load(path):
    return json.loads(read(path))


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def validate(data, kind):
    schema = load(KNOWLEDGE / 'schema.json')['definitions'][kind]
    jsonschema.Draft7Validator(schema).validate(data)


def inside(base, name):
    path = (base / name).resolve()
    if not path.is_relative_to(base.resolve()) or not path.is_file():
        raise ValueError(f'Missing or unsafe file: {name}')
    return path


def matches(req, board, profile, modules, symbols):
    return (all(not req.get(key) or value in req[key] for key, value in
                [('boards', board['id']), ('targets', board['target']), ('profiles', profile)])
            and board['id'] not in req.get('excludeBoards', [])
            and set(req.get('capabilities', [])) <= set(board['capabilities'])
            and (not req.get('anyCapabilities') or not set(req['anyCapabilities']).isdisjoint(board['capabilities']))
            and set(req.get('modules', [])) <= set(modules)
            and set(req.get('symbols', [])) <= set(symbols))


def api_symbols(name, path, shared=None):
    """Use type declarations for public instances, including nested and inherited classes."""
    text = read(path)
    lines = text.splitlines()
    tree = ast.parse(text)
    classes, objects, symbols, aliases = {}, {}, {}, {}

    def collect(nodes, prefix=''):
        for n in nodes:
            if isinstance(n, ast.ClassDef):
                classes[prefix + n.name] = n
                collect(n.body, prefix + n.name + '.')
            elif not prefix and isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name):
                objects[n.target.id] = ast.unparse(n.annotation)
            elif not prefix and isinstance(n, ast.Assign) and isinstance(n.value, ast.Call):
                for dst in n.targets:
                    if isinstance(dst, ast.Name):
                        objects[dst.id] = ast.unparse(n.value.func)
            elif not prefix and isinstance(n, ast.Assign) and isinstance(n.value, ast.Name):
                for dst in n.targets:
                    if isinstance(dst, ast.Name):
                        aliases[dst.id] = n.value.id
    collect(tree.body)
    # Resolve only the explicitly frozen shared driver classes, never execute firmware code.
    def inherit(nodes, seen):
        for node in nodes:
            if not isinstance(node, ast.ImportFrom) or node.module not in (shared or {}) or node.module in seen:
                continue
            imported = ast.parse(read(shared[node.module]))
            inherit(imported.body, seen | {node.module})
            for ref in node.names:
                alias = ref.asname or ref.name
                if not alias.startswith('_'):
                    continue
                for obj in imported.body:
                    if isinstance(obj, ast.ClassDef) and obj.name == ref.name:
                        classes[alias] = obj
    inherit(tree.body, set())

    local_nodes = set(ast.walk(tree))

    def emit(key, node, kind, fn=None):
        if any(part.startswith('_') for part in key.split('.')):
            return
        comments = gen_api._leading_comments(lines, node) if node in local_nodes else []
        prose, params = gen_mcp.parse_comments(comments, gen_api._collect_arg_names(fn.args) if fn else [])
        doc = prose or ast.get_docstring(node) or ''
        signature = gen_api._build_signature(key, fn.args) if fn else key
        if fn and fn.returns and kind != 'class':
            signature += ' -> ' + ast.unparse(fn.returns)
        symbols[key] = dict(name=key, kind=kind, signatures=[signature], doc=doc, params=params)

    def methods(cls, instance, seen):
        if cls not in classes or cls in seen:
            return
        seen.add(cls)
        node = classes[cls]
        for base in node.bases:
            methods(ast.unparse(base), instance, seen)
        for method in node.body:
            if isinstance(method, ast.FunctionDef) and method.name not in gen_api.SKIP_METHODS:
                prop = any(isinstance(d, ast.Name) and d.id == 'property' for d in method.decorator_list)
                emit(instance + '.' + method.name, method, 'property' if prop else 'method',
                     None if prop else method)

    for n in tree.body:
        if isinstance(n, ast.FunctionDef):
            emit(n.name, n, 'function', n)
    for key, node in classes.items():
        init = next((m for m in node.body if isinstance(m, ast.FunctionDef) and m.name == '__init__'), None)
        emit(key, node, 'class', init)
        methods(key, key, set())
    for instance, cls in objects.items():
        methods(cls, instance, set())
    for alias, cls in aliases.items():
        if cls in classes and not alias.startswith('_'):
            symbols[alias] = dict(symbols[cls], name=alias, signatures=[alias])
            methods(cls, alias, set())
    # Imported instance types such as educore.mqttclient: siot.MqttClient.
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module:
            stub = ROOT / 'stubs' / (node.module + '.pyi')
            if not stub.exists():
                continue
            for ref in node.names:
                for instance, cls in objects.items():
                    if cls == (ref.asname or ref.name) and cls not in classes:
                        imported = ast.parse(read(stub))
                        for c in imported.body:
                            if isinstance(c, ast.ClassDef) and c.name == ref.name:
                                for fn in c.body:
                                    if isinstance(fn, ast.FunctionDef) and not fn.name.startswith('_'):
                                        key = instance + '.' + fn.name
                                        symbols[key] = dict(name=key, kind='method', doc=ast.get_docstring(fn) or '',
                                                            signatures=[gen_api._build_signature(key, fn.args)])
    return symbols


def module_stub(base, name):
    filename = name + '.pyi'
    local = base / 'knowledge' / 'stubs' / filename
    return local if local.is_file() else ROOT / 'stubs' / filename


def sources(base, board):
    manifest = read(base / 'manifest.py')
    cmake = read(base / 'board.cmake')
    paths = {}
    for name in board['modules']:
        native = board['native'].get(name)
        if native:
            if '/' + native + '.c' not in cmake:
                raise ValueError(f'{name}: native source missing from board.cmake')
        elif f'"{name}.py"' not in manifest and f"'{name}.py'" not in manifest:
            raise ValueError(f'{name}: not frozen by manifest')
        stub = module_stub(base, name)
        paths[name] = stub if stub.exists() else inside(base, name + '.py')
    if board['extensions']:
        if base.name + '/extensions' not in manifest:
            raise ValueError('extensions directory not frozen')
        for path in sorted((base / 'extensions').glob('*.py')):
            if path.stem.startswith('_'):
                continue
            stub = module_stub(base, path.stem)
            paths[path.stem] = stub if stub.exists() else path
    return paths


def pinout(base, board):
    path = base / 'knowledge/gpio.json'
    if not path.exists():
        return []
    layout = load(path)
    pins = layout['pins']
    if len({p['gpio'] for p in pins}) != len(pins) or any(type(p['gpio']) is not int for p in pins):
        raise ValueError('Expected unique GPIO numbers')
    board['ports'] = layout['connectors']
    board['pinSemantics'] = {m: 'gpio' for m in (
        'mpython.MPythonPin', 'mpython.Button', 'educore.pin', 'servo.Servo', 'machine.Pin',
        'labplus_io', 'hcsr04.HCSR04', 'ir_remote.IRReceiver', 'pm25.PM25')}
    interfaces = board.setdefault('product', {}).setdefault('interfaces', {})
    for name, port in layout['connectors'].items():
        labels = dict(zip(port['roles'], port['pins']))
        contacts = [labels.get(k, k) for k in port.get('contacts', port['roles'])]
        interfaces[name] = ' ｜ '.join(filter(None, (port.get('side'), '、'.join(contacts), port.get('bus'))))
    return [dict(entry, port='GPIO%d' % entry['gpio'],
                 digital=' / '.join(t for mode, t in [('digital_in', '输入'), ('digital_out', '输出')]
                                    if mode in entry['capabilities']) or '—',
                 analog='ADC1_CH%d' % entry['adcChannel'] if 'adc' in entry['capabilities'] else '—',
                 pwm='输出' if 'pwm' in entry['capabilities'] else '—')
            for entry in pins]


def copy_asset(base, file, output, extensions):
    if not re.fullmatch(r'[a-zA-Z0-9_./-]+', file) or '..' in file or file.startswith('/'):
        raise ValueError(f'Unsafe asset path: {file}')
    path = inside(base, file)
    if path.suffix.lower() not in extensions:
        raise ValueError(f'Unexpected asset type: {file}')
    data = path.read_bytes()
    if path.suffix.lower() == '.pdf' and not data.startswith(b'%PDF-'):
        raise ValueError(f'Invalid PDF: {file}')
    name = 'assets/' + hashlib.sha256(data).hexdigest()[:16] + '-' + path.name
    (output / 'assets').mkdir(exist_ok=True)
    (output / name).write_bytes(data)
    return name


def materials(base, board, output):
    for photo in board.get('photos', []):
        photo['file'] = copy_asset(base / 'knowledge', photo['file'], output, {'.jpg', '.png', '.webp', '.jpeg'})
    for item in board['resources']:
        if ('file' in item) == ('url' in item):
            raise ValueError('Specify exactly one of file or url')
        if 'url' in item:
            if not re.fullmatch(r'https://[A-Za-z0-9.-]+/[^\s]+', item['url']):
                raise ValueError('Only HTTPS links are allowed')
        else:
            file = item.pop('file')
            folder = KNOWLEDGE if file.startswith('parts/') else base / 'knowledge'
            types = {
                'model': {'.step', '.stp', '.stl', '.3mf'},
                'pinout': {'.png', '.webp', '.jpg', '.jpeg', '.pdf'},
                'dimensions': {'.png', '.webp', '.jpg', '.jpeg', '.pdf'},
            }
            item['url'] = copy_asset(folder, file, output, types.get(item.get('kind'), {'.pdf'}))
    if 'partition' in board:
        rows = csv.reader(read(inside(base / 'port', board.pop('partition'))).splitlines())
        board['partitions'] = [{'name': r[0].strip(), 'offset': r[3].strip(), 'bytes': int(r[4], 0)}
                               for r in rows if r and not r[0].startswith('#')]
    return board


def examples_for(board, profile, rules, modules, symbols, compiled=None):
    results = []
    for item in rules['examples']:
        req = item['requires']
        if not matches(req, board, profile, modules, symbols):
            continue
        path = inside(ROOT / 'example', PurePosixPath(item['path']).relative_to('example'))
        code = read(path)
        tree = ast.parse(code)
        used = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        used.update(a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names)
        if compiled is not None and not used <= compiled - set(board['hiddenModules']):
            continue
        unknown = used - set(modules) - {'time', 'machine', 'math', 'os', 'sys', 'gc', 'struct', 'json', 'errno'}
        if unknown:
            raise ValueError(f'Example imports not registered: {unknown} in {path}')
        results.append(dict(item, code=code, modules=sorted(used)))
    return results


def board_spec(path):
    board = load(path)
    validate(board, 'board')
    hardware = path.with_name('hardware.json')
    if hardware.exists():
        if 'peripherals' in board:
            raise ValueError('Declare peripherals only in hardware.json')
        hw = load(hardware)
        validate(hw, 'hardware')
        board['peripherals'] = hw['peripherals']
    board.setdefault('peripherals', [])
    return board


def compiled_modules(board, inv, usable):
    """Keep raw inventory for auditing and expose only matching reference members."""
    modules = board['modules']
    # The official imageio chapter documents a class exported by image.
    if 'imageio' in modules and 'imageio' not in inv['modules'] and 'image' in modules:
        for symbol in modules.pop('imageio'):
            name = symbol['name']
            if not name.startswith('ImageIO'):
                name = 'ImageIO.' + name
            modules['image'].append(dict(symbol, name=name, id='image.' + name))
    inventory.annotate(inv, board)
    for name, entries in list(modules.items()):
        actual = inv['modules'][name]['symbols'] if name in usable else {}
        matched = [s for s in entries if s['name'] in actual]
        if matched:
            modules[name] = matched
        else:
            del modules[name]


def build_board(path, profile, rules, output, common, inv=None):
    board = board_spec(path)
    base = path.parents[1]
    name, target = board['id'], board['target']
    if base.name != name or name not in board_model.TARGET_CAPABILITIES[target]['boards']:
        raise ValueError(f'{name}: board directory and IDF_TARGET must match')
    header = read(base / 'boardconfig.h')
    if not re.search(r'#define\s+ESP_VISION_BOARD_TYPE\s+"' + re.escape(name) + r'"', header):
        raise ValueError(f'{name}: firmware identity mismatch')
    info = board_model.board_info(name, target)
    settings, definitions = catalog.settings(base, board)
    board['chip'] = info['chip']
    board['profile'] = profile
    config = board.pop('profiles')[profile]
    board['pins'] = pinout(base, board)
    details = board.get('product', {}).pop('pinDetails', {})
    if details:
        if {key: item['gpio'] for key, item in details.items()} != {p['port']: p['gpio'] for p in board['pins']}:
            raise ValueError('Product pin details do not match firmware mapping')
        for pin in board['pins']:
            pin.update(details[pin['port']])
    materials(base, board, output)
    paths = sources(base, board)
    shared, libraries = catalog.manifest_inputs(base)
    for key, path in shared.items():
        if not key.startswith('_'):
            stub = module_stub(base, key)
            paths[key] = stub if stub.is_file() else path
    for name in sorted(libraries):
        if name.isidentifier() and name not in paths:
            stub = base / 'knowledge/stubs' / (name + '.pyi')
            if stub.is_file():
                paths[name] = stub
    extra = {n: api_symbols(n, p, shared) for n, p in paths.items()}
    # The shared port has a public stub. The display.lvgl rule and compiled
    # exports below gate it independently of the generated LVGL bindings.
    extra['lvgl_port'] = api_symbols('lvgl_port', module_stub(base, 'lvgl_port'), shared)
    module_data, module_rules = catalog.module_requirements(base)
    canonical = {}
    if 'bluebit' in paths:
        for stmt in ast.parse(read(paths['bluebit'])).body:
            if not isinstance(stmt, ast.ImportFrom):
                continue
            for ref in stmt.names:
                for key, entry in extra[stmt.module].items():
                    if key == ref.name or key.startswith(ref.name + '.'):
                        extra['bluebit'][key] = entry
                        canonical['bluebit.' + key] = stmt.module + '.' + key
    for m in common:
        if m['name'] in info['modules'] and m['name'] not in extra:
            extra[m['name']] = {s['name']: s for s in m['symbols']
                                if target in s['targets'] or ('barcode' in info['modules']
                                                             and 'barcode' in s['name'].lower())}
    modules = {}
    overrides = board.pop('overrides')
    ids = {m + '.' + k for m, group in extra.items() for k in group}
    catalog.derive(board, settings, definitions, ids, libraries, config['exclude'], inv)
    if 'display.lcd' in board['capabilities']:
        size = [re.search(r'#define\s+ESP_VISION_LCD_' + axis + r'\s+\(?(\d+)', header)
                for axis in ('WIDTH', 'HEIGHT')]
        if all(size):
            board['resolution'] = [int(m.group(1)) for m in size]
    if not set(overrides) <= ids:
        raise ValueError(f'Unknown overrides: {set(overrides) - ids}')
    for mod, group in sorted(extra.items()):
        symbols = []
        for key, symbol in group.items():
            sid = mod + '.' + key
            override = overrides.get(sid, {})
            original = canonical.get(sid, sid)
            conditions = [v for group_rules in (rules['symbols'], module_rules)
                          for k, v in group_rules.items() if original == k or original.startswith(k + '.')]
            conditions.append(override.get('requires', {}))
            if not all(matches(c, board, profile, extra, ids) for c in conditions):
                continue
            deps = {k: sorted(set(x for c in conditions for x in c.get(k, [])))
                    for k in ('capabilities', 'files', 'external')}
            semantics = board.get('pinSemantics', {})
            if sid in semantics or (mod in semantics and '.' not in key):
                override = dict(override, integerPin=semantics.get(sid, semantics.get(mod)))
            if 'education.educore' in deps['capabilities']:
                override = dict(override, audience='EduCore', doc='仅供 EduCore 教学环境使用。' +
                                override.get('doc', symbol.get('doc', '')))
            symbols.append(dict(symbol | override, id=sid, targets=[target], requires=deps))
        if symbols:
            modules[mod] = symbols
    board['modules'] = modules
    if inv:
        compiled_modules(board, inv, settings['compiled'][0])
    hidden = set(extra) - set(modules)
    if inv:
        hidden.update(set(inv['modules']) - settings['compiled'][0])
    hidden.update(m['name'] for m in common if m['name'] not in info['modules'] and m['name'] not in paths)
    for name, requirement in rules['symbols'].items():
        if '.' not in name and not matches(requirement, board, profile, extra, ids):
            hidden.add(name)
    board['hiddenModules'] = sorted(hidden)
    board['hiddenChapters'] = sorted(name for name, needs in rules.get('chapters', {}).items()
                                     if not set(needs) <= set(board['capabilities']))
    visible = {s['id'] for syms in modules.values() for s in syms}
    if any(p['capability'] not in definitions for p in board['peripherals']):
        raise ValueError('Unknown peripheral capability')
    board['peripherals'] = [p for p in board['peripherals'] if p['capability'] in board['capabilities']]
    for dev in board['peripherals']:
        if dev['api'] not in visible:
            raise ValueError(f"Missing peripheral API: {dev['api']}")
    catalog.attach(base, board, settings, definitions, shared, libraries, paths, visible, ids, module_data)
    usable = {m['api'] for m in board['externalModules']}
    for binding in module_data.get('modules', {}).values():
        if binding['api'] not in usable:
            visible.discard(binding['api'])
    if inv:
        visible &= settings['compiled'][1]
    # LVGL widgets are generated from the selected firmware.
    example_modules = set(modules)
    if inv and 'display.lvgl' in board['capabilities']:
        example_modules.update({'lvgl', 'lvgl_port'} & settings['compiled'][0])
        visible.update(s for s in settings['compiled'][1] if s.startswith(('lvgl.', 'lvgl_port.')))
    board['examples'] = examples_for(board, profile, rules, example_modules, visible,
                                      settings['compiled'][0] if inv else None)
    for module in board['externalModules']:
        for opt in module.get('options', []):
            template = opt['api'].split('.')[1]
            src = inside(ROOT / 'example', 'labplus/io/' + template + '.py')
            code = read(src)
            ast.parse(code)
            board['examples'].append(dict(
                id='io_' + module['id'] + '_' + template, moduleId=module['id'],
                title=module['name'] + ' · ' + template, description=module['note'],
                path=src.relative_to(ROOT).as_posix(), code=code, modules=['labplus_io'],
                requires=dict(symbols=[opt['api']], external=[module['name'], '请先确认供电、线序和电平'])))
    if board['first'] not in {e['id'] for e in board['examples']}:
        # A trimmed build may not have the hardware or module for the introductory exercise.
        board['first'] = None
        board['start'] = []
    board['guides'] = [dict(id=doc, lang=lang, title=title, body=text)
                       for doc in board['guides'] for lang in ('zh_CN', 'en')
                       for title, text, _ in [gen_mcp._rst_prose(str(inside(ROOT / 'docs' / lang, doc + '.rst')))]]
    for article in sorted((base / 'knowledge' / 'guides').glob('*/*.md')):
        if article.parent.name not in ('en', 'zh_CN'):
            raise ValueError(f'Unknown language: {article}')
        title, _, body = read(article).partition('\n')
        if not title.startswith('# ') or not body.strip():
            raise ValueError(f'Missing guide title or body: {article}')
        board['guides'].append(dict(id=article.stem, lang=article.parent.name, title=title[2:], body=body))
    return board


def api_chapter(path):
    """Extract narrative sections, code and tables from the maintained Chinese API guides."""
    content = path.read_text(encoding='utf-8').split('.. include:: _generated/')[0]
    blocks = []
    for section in re.split(r'(?m)^(?=\S)', content):
        section = section.strip()
        if not section or section.startswith((':link_to_translation:', '.. seealso::')):
            continue
        if section.startswith('.. code-block::'):
            language, _, body = section.partition('\n')
            if language.endswith('python'):
                blocks.append(dict(code=textwrap.dedent(body).strip()))
        elif section.startswith('.. literalinclude::'):
            sample = (path.parent / section.splitlines()[0].split('::', 1)[1].strip()).resolve()
            if sample.is_relative_to(ROOT / 'example') and sample.suffix == '.py' and sample.is_file():
                blocks.append(dict(code=sample.read_text(encoding='utf-8').strip()))
        elif section.startswith('.. list-table::'):
            rows = [re.split(r'\n\s+- ', row.strip()) for row in re.split(r'\n\s+\* - ', section)[1:]]
            if rows:
                blocks.append(dict(rows=rows))
        elif section.startswith('.. note::'):
            blocks.append(dict(text=section[10:].strip()))
        elif section.startswith('.. '):
            continue
        elif re.fullmatch(r'={3,}', section) and blocks:
            blocks.clear()
        elif re.fullmatch(r'[-~^]{3,}', section) and blocks and 'text' in blocks[-1]:
            blocks[-1] = dict(heading=blocks[-1]['text'])
        elif not re.fullmatch(r'[-=~^]{3,}', section):
            blocks.append(dict(text=section))
    return blocks


def api_chapters(boards):
    root = ROOT / 'docs' / 'zh_CN' / 'api-reference'
    names = {'micropython'}
    for board in boards:
        names.update(board['modules'])
        names.update((board.get('inventory') or {}).get('modules', {}))
    chapters = {p.stem: api_chapter(p) for p in sorted(root.glob('*.rst')) if p.stem in names and p.stem != 'index'}
    for name, blocks in load(KNOWLEDGE / 'api-guides.json').items():
        if name in names:
            chapters.setdefault(name, []).extend(blocks)
    return chapters


def wiki_topics():
    topics = load(KNOWLEDGE / 'wiki-topics.json')
    sources = {source['id'] for source in topics['sources']}
    if len(sources) != len(topics['sources']) or sources & {'inventory', 'other'}:
        raise ValueError('Duplicate or reserved API source')
    for source in topics['sources'] + topics['modules']:
        if not re.fullmatch('[a-z][a-z0-9-]*', source['id']):
            raise ValueError('Invalid API source or topic')
        if any(not url.startswith('https://') for url in source.get('links', {}).values()):
            raise ValueError('API reference links must use HTTPS')
    for group in topics['modules']:
        if group['source'] not in sources | {'inventory'}:
            raise ValueError(f"Unknown API source for {group['id']}")
        if group['id'] in sources and group['source'] != group['id']:
            raise ValueError('Conflicting API source and topic routes')
    for section in ('modules', 'examples'):
        ids, items = set(), set()
        for group in topics[section]:
            key = group['id']
            if not re.fullmatch('[a-z][a-z0-9-]*', key) or key in ids or key == 'other':
                raise ValueError(f'Duplicate or invalid topic: {key}')
            ids.add(key)
            for item in group['items']:
                if item in items:
                    raise ValueError(f'Duplicate {section} topic item: {item}')
                items.add(item)
    return topics


def render_site(out, boards, version, sha, standalone=False):
    payload = dict(schemaVersion=1, wikiTopics=wiki_topics(),
                   sourceCommit=sha, firmwareVersion=version, boards=boards)
    snapshot = hashlib.sha256(dump(payload).encode()).hexdigest()
    payload['snapshotVersion'] = snapshot
    data = dump(payload)
    (out / 'labplus.json').write_text(data, encoding='utf8')
    template = read(HERE / 'wiki.html')
    # JSON is a data island, not executable script or a remote network request.
    if standalone:
        template = template.replace('data-directory="all"', 'data-directory="local"')
    html = template.replace('<!--CATALOG-->', data.replace('<', r'\u003c'))
    hardware = {}
    for board in boards:
        path = ROOT / 'boards' / board['id'] / 'knowledge' / 'hardware-guide.json'
        if path.is_file():
            hardware[board['id']] = load(path)
    manual = dict(chapters=api_chapters(boards), hardware=hardware)
    html = html.replace('<!--MANUAL-->', dump(manual).replace('<', r'\u003c'))
    (out / 'index.html').write_text(html, encoding='utf8')
    return snapshot


def board_pack(base, board, topics):
    """Adapt one official pack to a single board/profile for the stock MCP --pack loader."""
    target = board['target']
    inventory_data = board.get('inventory')
    exports = inventory_data['modules'] if inventory_data else {}
    sources = {m: g['source'] for g in topics['modules'] for m in g['items']}
    modules = {}
    for module in base['modules']:
        name = module['name']
        if name in board['hiddenModules']:
            continue
        if module['source'] != 'micropython' or name in board['modules'] or name not in exports:
            continue
        actual = exports[name]
        if actual['unresolvedImports']:
            continue
        symbols = [dict(s, targets=[target]) for s in module['symbols'] if s['name'] in actual['symbols']]
        if symbols:
            modules[name] = dict(module, targets=[target], symbols=symbols)
    for name, entries in board['modules'].items():
        source = sources.get(name, 'labplus')
        if name in board['hiddenModules'] or (inventory_data and name not in exports):
            continue
        modules[name] = dict(name=name, source=source, targets=[target], symbols=entries)
    if 'display.lvgl' in board['capabilities'] and inventory_data:
        for name in ('lvgl', 'lvgl_port'):
            if name in modules:
                continue
            actual = exports[name]['symbols']
            entries = [dict(name=key, kind=member['kind'], signatures=member.get('signatures', []),
                            targets=[target], doc='', evidence=member['evidence'])
                       for key, member in actual.items() if not key.startswith('_')]
            modules[name] = dict(name=name, source=sources[name], targets=[target], symbols=entries)
    # Stock MiniSearch keys examples by file path. Several modules share one I/O template.
    by_path = {}
    for entry in board['examples']:
        path = entry['path']
        if path in by_path:
            by_path[path]['title'] += ' / ' + entry['title']
        else:
            by_path[path] = dict(entry, targets=[target])
    examples = list(by_path.values())
    # A generic upstream example is not evidence that a board can run it.
    docs = [dict(page, targets=[target]) for page in base['docs']
            if page['id'] in ('how-to/agent-code-generation', 'concepts/micropython', 'storage/index')]
    for guide in board['guides']:
        docs.append(dict(id=guide['lang'] + '/' + guide['id'], kind='labplus', title=guide['title'],
                         bodyMd=guide['body'], targets=[target]))
    for item in board['peripherals']:
        docs.append(dict(id='hardware/' + item['capability'], kind='hardware', title=item['name'],
                         bodyMd=' / '.join([item['part'], item['bus'], item['api']]), targets=[target]))
    counts = dict(modules=len(modules), symbols=sum(len(m['symbols']) for m in modules.values()),
                  docs=len(docs), examples=len(examples))
    for key, source in [('espVision', 'esp-vision'), ('micropython', 'micropython')]:
        items = [m for m in modules.values() if m['source'] == source]
        counts[key + 'Modules'] = len(items)
        counts[key + 'Symbols'] = sum(len(m['symbols']) for m in items)
    meta = dict(base['meta'], targets=[target], board=board['id'], profile=board['profile'],
                langs=['en', 'zh_CN'], counts=counts, basis=board['capabilityBasis'],
                appSha256=inventory_data['appSha256'] if inventory_data else None)
    flags = {f['id']: f['status'] in ('enabled', 'declared') for f in board['features']
             if f['status'] not in ('unknown', 'external')}
    flags['barcode'] = 'barcode' in board_model.board_info(board['id'], target)['modules']
    caps = dict(target=target, modules=sorted(modules), boards=[board['id']], features=flags)
    return dict(schemaVersion=base['schemaVersion'], meta=meta, capabilities=[caps],
                modules=list(modules.values()), docs=docs, examples=examples)


def generate(out, version, firmware=None, profile="standard"):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._+-]{0,127}', version):
        raise ValueError('Expected one exact firmware version')
    rules = load(KNOWLEDGE / 'rules.json')
    validate(rules, 'rules')
    recognition = load(KNOWLEDGE / 'capabilities/rules.json')
    validate(recognition, 'recognition')
    if len({e['id'] for e in rules['examples']}) != len(rules['examples']):
        raise ValueError('Duplicate example ID')
    sha = subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], text=True).strip()
    official = gen_mcp.build_pack(version)
    common = [m for m in official['modules'] if m['source'] == 'esp-vision']
    boards = []
    selected = None
    if firmware:
        match = re.search(r'(?m)^MICROPY_BOARD:\w+=(\w+)$', read(firmware / 'CMakeCache.txt'))
        if not match:
            raise ValueError('Unknown build board')
        selected = (match[1], profile)
    for path in sorted((ROOT / 'boards').glob('*/knowledge/board.json')):
        spec = board_spec(path)
        for current in spec['profiles']:
            inv = None
            if (spec['id'], current) == selected:
                inv = inventory.inspect_build(firmware, dict(spec, profile=current), version, api_symbols)
            board = build_board(path, current, rules, out, common, inv)
            if inv:
                board['inventory'] = inv
            boards.append(board)
    if not boards:
        raise ValueError('No boards discovered')
    # A source-only catalog cannot prove generated bindings. Still validate the
    # paths and syntax of examples gated by a build-only capability.
    build_only = {key for key, spec in recognition.items() if spec.get('buildApi')}
    expected = set()
    for example in rules['examples']:
        if build_only.intersection(example['requires'].get('capabilities', [])):
            path = inside(ROOT / 'example', PurePosixPath(example['path']).relative_to('example'))
            ast.parse(read(path), filename=str(path))
        else:
            expected.add(example['id'])
    missing = expected - {e['id'] for b in boards for e in b['examples']}
    if missing and not firmware:
        raise ValueError(f'Examples unavailable on all boards: {missing}')
    if firmware:
        matched = [b for b in boards if 'inventory' in b]
        if len(matched) != 1:
            raise ValueError('Unknown build board or profile')
        result = matched[0]['inventory']
        print('Firmware inventory:', len(result['modules']), 'modules,',
              sum(len(m['symbols']) for m in result['modules'].values()), 'members,',
              len(result['referenceOnly']), 'reference-only entries')
        inventory.export(out, result)
    for board in boards:
        folder = out / board['id'] / board['profile']
        folder.mkdir(parents=True, exist_ok=True)
        meta = dict(board=board['id'], target=board['target'], firmwareVersion=version, profile=board['profile'],
                    basis=board['capabilityBasis'], appSha256=board.get('inventory', {}).get('appSha256'))
        for filename, key in [('capabilities', 'features'), ('external-modules', 'externalModules')]:
            (folder / (filename + '.json')).write_text(dump({**meta, key: board[key]}), encoding='utf8')
        if 'inventory' in board:
            inventory.export(folder, board['inventory'])
        files = [photo['file'] for photo in board.get('photos', [])]
        files.extend(r['url'] for r in board['resources'] if r['url'].startswith('assets/'))
        for file in set(files):
            (folder / 'assets').mkdir(exist_ok=True)
            shutil.copy2(inside(out, file), folder / file)
        render_site(folder, [board], version, sha, standalone=True)
        (folder / 'mcp-pack.json').write_text(dump(board_pack(official, board, wiki_topics())), encoding='utf8')
    snapshot = render_site(out, boards, version, sha)
    for board in boards:
        print(board['id'], board['profile'], len(board['modules']), 'modules,', len(board['examples']), 'examples')
    print(version, snapshot)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--firmware-build', type=Path)
    parser.add_argument('--profile', default='standard')
    args = parser.parse_args()
    out = args.out.resolve()
    if out.is_relative_to(ROOT):
        raise ValueError('Choose a dedicated output directory outside the checkout')
    if not args.firmware_build and (out / 'python-api.json').exists():
        parser.error('Use a fresh output directory or supply --firmware-build to refresh the API inventory')
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        generate(Path(tmp), args.version, args.firmware_build, args.profile)
        shutil.copytree(tmp, out, dirs_exist_ok=True)


if __name__ == '__main__':
    main()
