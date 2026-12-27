# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Static MicroPython inventory for one completed firmware build. Never import device code."""
import ast
import csv
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[4]


def text(path):
    return path.read_text(encoding='utf-8', errors='replace')


def native(header, preprocessed):
    registrations = dict(re.findall(r'MP_ROM_QSTR\(MP_QSTR_(\w+)\),\s*MP_ROM_PTR\(&(\w+)\)', header))
    if 'builtins' not in registrations:
        raise ValueError('No MicroPython registrations')
    tables, dictionaries, owners, kinds = {}, {}, {}, {}
    # Preprocessed data reflects the selected port and #if branches. Link dictionary
    # pointers instead of assigning all QSTRs (including internal names) to the API.
    declaration = re.compile(r'\b(mp_(?:rom_map_elem|map_elem|obj_dict|obj_type|obj_module|obj_fun_builtin_\w+)_t)\s+'
                             r'(\w+)\s*(?:\[\s*\])?\s*=\s*\{([^;]*?)\}\s*;', re.S)
    arity, type_names = {}, {}
    unit = 0
    for chunk in re.split(r'(?m)^# 0 "([^"\n]+\.(?:c|cpp|cc))"\s*$', preprocessed)[2::2] or [preprocessed]:
        unit += 1
        chunk = re.sub(r'(?m)^[ \t]*#.*$', '', chunk)
        for kind, name, body in declaration.findall(chunk):
            key = (unit, name)
            if kind.endswith('map_elem_t'):
                entries = {}
                for entry in re.findall(r'\{([^{}]+)\}', body):
                    label = re.search(r'MP_QSTR_(\w+)', entry)
                    if not label or label[1] == '__name__':
                        continue
                    pointer = re.search(r'&\s*(\w+)', entry)
                    entries[label[1]] = (unit, pointer[1] if pointer else '')
                tables[key] = entries
            elif kind == 'mp_obj_dict_t':
                target = re.search(r'\.table\s*=\s*(?:\([^()]*\)\s*)*(\w+)', body)
                if target:
                    offset = sum(map(int, re.findall(r'\+\s*(\d+)', body[target.end():])))
                    size = re.search(r'\.used\s*=\s*(\d+)\s*,', body)
                    limit = int(size[1]) if size else None
                    if not size:
                        trim = re.search(r'\.used\s*=.*?\s-\s*([\d() +]+),', body)
                        if trim:
                            limit = len(tables.get((unit, target[1]), {})) - sum(map(int, re.findall(r'\d+', trim[1])))
                    dictionaries[key] = ((unit, target[1]), offset, limit)
            elif kind == 'mp_obj_module_t':
                kinds[key] = 'module'
                target = re.search(r'\.globals\s*=[^&]*&\s*(\w+)', body)
                if target:
                    owners[key] = (unit, target[1])
            elif kind == 'mp_obj_type_t':
                kinds[key] = 'class'
                label = re.search(r'\.name\s*=\s*MP_QSTR_(\w+)', body)
                if label:
                    type_names[key] = label[1]
                index = re.search(r'\.slot_index_locals_dict\s*=\s*(\d+)', body)
                slots = re.search(r'\.slots\s*=\s*\{([^}]+)', body)
                if index and slots:
                    values = slots[1].split(',')
                    if 0 < int(index[1]) <= len(values):
                        owners[key] = (unit, values[int(index[1])-1].strip().lstrip('&'))
            else:
                kinds[key] = 'function'
                fixed = re.search(r'mp_type_fun_builtin_(\d+)\b', body)
                if fixed:
                    arity[key] = int(fixed[1])
    lookup = {}
    for obj in kinds:
        lookup[obj[1]] = obj if obj[1] not in lookup else None

    by_name = {}
    for key in dictionaries:
        by_name[key[1]] = key if key[1] not in by_name else None

    def walk(obj, prefix, seen, result):
        ref = owners.get(obj, (None, ''))
        if ref not in dictionaries:
            ref = by_name.get(ref[1])
        table, start, length = dictionaries.get(ref, (None, 0, None))
        stop = None if length is None else start + length
        for name, ptr in list(tables.get(table, {}).items())[start:stop]:
            dest = ptr if ptr in kinds else lookup.get(ptr[1])
            key = prefix + name
            kind = kinds.get(dest, 'attribute')
            result[key] = dict(kind=kind, evidence='native')
            if dest in arity:
                result[key]['cArity'] = arity[dest]
            if dest in owners and dest not in seen:
                walk(dest, key + '.', seen | {dest}, result)

    modules = {}
    for name, symbol in registrations.items():
        obj = lookup.get(symbol)
        members = {}
        walk(obj, '', {obj}, members)
        if not members and name != '__main__':
            raise ValueError(f'{name}: missing export table, need full genhdr/qstr.i.last')
        # Image results (blob, histogram, etc.) have instance dictionaries but
        # are not constructors in the module namespace.
        if name == 'image':
            for key, label in type_names.items():
                if key[0] == obj[0] and label not in members and not label.startswith('_'):
                    instance = {}
                    walk(key, label + '.', {key}, instance)
                    if instance:
                        members[label] = dict(kind='result type', evidence='instance')
                    for path, member in instance.items():
                        members[path] = dict(member, evidence='instance')
        modules[name] = members
    mutable = re.search(r'sys_mutable_keys\[\]\s*=\s*\{([^}]+)', preprocessed)
    if mutable and 'sys' in modules:
        for key in re.findall(r'MP_QSTR_(\w+)', mutable[1]):
            modules['sys'][key] = dict(kind='attribute', evidence='native')
    return modules


def sources(board, port, names):
    mp = port.parents[1]
    roots = [board, ROOT / 'modules/labplus', ROOT / 'modules',
             port / 'modules', mp / 'extmod', mp / 'extmod/asyncio']
    extra = {}
    filenames = {Path(f).name for f in names.values()}
    for root in [ROOT / 'example', mp / 'lib/micropython-lib']:
        for p in root.rglob('*.py'):
            if p.name in filenames:
                extra.setdefault(p.name, []).append(p)
    paths = {}
    for name in names.values():
        options = [root / name for root in roots if (root / name).is_file()]
        if not options:
            options = [p for p in extra.get(Path(name).name, []) if p.as_posix().endswith('/' + name)]
        if len(options) == 1:
            paths[name] = options[0]
    return paths


def frozen_files(c):
    return sorted(set(re.findall(r'(?m)^// - frozen file name: ([\w./-]+\.py)\s*$', c)))


def inspect_build(folder, board, version, extract):
    info = json.loads(text(folder / 'project_description.json'))
    cache = text(folder / 'CMakeCache.txt')
    match = re.search(r'(?m)^MICROPY_BOARD:\w+=(\w+)$', cache)
    if (not match or match[1] != board['id'] or info['target'] != board['target']
            or info['project_version'] != version):
        raise ValueError('Board, target or firmware version mismatch')
    binary = folder / info['app_bin']
    header = text(folder / 'genhdr/moduledefs.h')
    modules = native(header, text(folder / 'genhdr/qstr.i.last'))
    origins = {name: ['native'] for name in modules}
    frozen = frozen_files(text(folder / 'frozen_content.c'))
    if not frozen:
        raise ValueError('Missing frozen file list')
    if any('..' in Path(f).parts or Path(f).is_absolute() for f in frozen):
        raise ValueError('Invalid frozen path')
    files = {f[:-3].replace('/', '.').removesuffix('.__init__'): f for f in frozen}
    if len(files) != len(frozen):
        raise ValueError('Conflicting frozen module paths')
    paths = sources(ROOT / 'boards' / board['id'], Path(info['project_path']), files)
    shared = {name: paths[f] for name, f in files.items() if f in paths}
    missing, trees = [], {}
    for name, f in files.items():
        origins.setdefault(name, []).append('frozen')
        entries = modules.setdefault(name, {})
        if f not in paths:
            missing.append(f)
            continue
        path = paths[f]
        tree = trees[name] = ast.parse(text(path))
        for key, item in extract(name, path, shared).items():
            entries[key] = dict(kind=item['kind'], signatures=item['signatures'], evidence='source')
        collect(tree.body, entries)
    dependencies, edges = {}, {}
    for name, tree in trees.items():
        imports = set()
        for node in tree.body:
            if isinstance(node, ast.Import):
                imports.update(a.name for a in node.names)
            if isinstance(node, ast.ImportFrom) and node.module:
                if not node.level:
                    imports.add(node.module)
                elif node.level == 1 and (name == 'lpui' or name.startswith('lpui.')):
                    imports.add('lpui.' + node.module)
        edges[name] = imports
        dependencies[name] = sorted(m for m in imports if m not in modules and
                                    not any(n.startswith(m + '.') for n in modules))
    changed = True
    while changed:
        changed = False
        for name, imports in edges.items():
            for dep in imports:
                missing_deps = set(dependencies.get(dep, [])) - set(dependencies[name])
                if missing_deps:
                    dependencies[name] = sorted(set(dependencies[name]) | missing_deps)
                    changed = True
    reexports(trees, modules, dependencies)
    board_instances(getattr(trees.get('mpython'), 'body', []), modules, dependencies)
    return dict(referenceOnly={}, board=board['id'], target=board['target'], profile=board['profile'], firmwareVersion=version,
                appSha256=hashlib.sha256(binary.read_bytes()).hexdigest(), missingSources=missing,
                nativeCount=sum('native' in v for v in origins.values()), frozenCount=len(files),
                modules={m: dict(origins=origins[m], file=files.get(m), unresolvedImports=dependencies.get(m, []),
                                symbols=dict(sorted(entries.items())))
                         for m, entries in sorted(modules.items())})


def annotate(result, board):
    modules = {name: value['symbols'] for name, value in result['modules'].items()}
    unmatched = {}
    for name, items in board['modules'].items():
        for item in items:
            key = item['name']
            if key not in modules.get(name, {}):
                unmatched[item['id']] = item['signatures']
            elif 'signatures' not in modules[name][key]:
                modules[name][key]['signatureSource'] = 'reference'
                modules[name][key]['signatures'] = item['signatures']
            elif modules[name][key].get('evidence') == 'reexport' and item.get('signatures'):
                modules[name][key]['signatures'] = item['signatures']
                modules[name][key]['signatureSource'] = 'reference'
    result['referenceOnly'] = unmatched


def board_instances(nodes, modules, dependencies):
    # mpython delegates public instance members to the supplied factory.
    for node in nodes:
        if (isinstance(node, ast.Assign) and isinstance(node.value, ast.Call)
                and isinstance(node.targets[0], ast.Name)):
            owner = 'mpython'
            if node.targets[0].id.startswith('_'):
                continue
            factory = ast.unparse(node.value.func)
            if factory == '_LazyPeripheral' and node.value.args:
                factory = ast.unparse(node.value.args[0])
            elif factory == '_BoardDevice' and len(node.value.args) == 2:
                # Only expose methods backed by an actual frozen driver.
                if not all(isinstance(a, ast.Constant) and isinstance(a.value, str) for a in node.value.args):
                    continue
                owner, factory = (a.value for a in node.value.args)
                if owner not in modules or dependencies.get(owner):
                    continue
            elif factory.startswith('_'):
                continue
            for key, member in list(modules[owner].items()):
                if key.startswith(factory + '.') and '.' not in key[len(factory)+1:]:
                    alias = node.targets[0].id + key[len(factory):]
                    modules['mpython'].setdefault(alias, dict(member, evidence='reexport', via=owner + '.' + key))


def collect(nodes, entries, prefix='', conditional=False):
    for node in nodes:
        if isinstance(node, (ast.If, ast.Try)):
            collect(node.body + node.orelse, entries, prefix, True)
            continue
        if isinstance(node, ast.ClassDef):
            if node.name.startswith('_'):
                continue
            entries.setdefault(prefix + node.name, dict(kind='class', evidence='conditional' if conditional else 'source'))
            collect(node.body, entries, prefix + node.name + '.', conditional)
            for fn in node.body:
                if isinstance(fn, ast.FunctionDef) and fn.name == '__init__':
                    for assignment in ast.walk(fn):
                        if not isinstance(assignment, ast.Assign):
                            continue
                        for field in assignment.targets:
                            if (isinstance(field, ast.Attribute) and getattr(field.value, 'id', '') == 'self'
                                    and not field.attr.startswith('_')):
                                entries.setdefault(prefix + node.name + '.' + field.attr,
                                                   dict(kind='instance attribute', evidence='conditional'))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith('_'):
            entries.setdefault(prefix + node.name, dict(kind='method' if prefix else 'function',
                               signatures=[node.name + '(' + ast.unparse(node.args) + ')'],
                               evidence='conditional' if conditional else 'source'))
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and not target.id.startswith('_'):
                    entries.setdefault(prefix + target.id, dict(kind='attribute',
                                       evidence='conditional' if conditional else 'source'))


def reexports(trees, modules, dependencies=None):
    for name, tree in sorted(trees.items()):
        exports = list(tree.body)
        # LPUI loads larger widgets lazily. Only count explicitly published
        # globals backed by an import from a frozen sibling module.
        if name == 'lpui':
            for fn in tree.body:
                if isinstance(fn, ast.FunctionDef) and fn.name == '__getattr__':
                    public = {k for n in fn.body if isinstance(n, ast.Global) for k in n.names}
                    for n in ast.walk(fn):
                        if (isinstance(n, ast.ImportFrom) and n.level == 1 and n.module
                                and not (dependencies or {}).get('lpui.' + n.module)):
                            exports.append(ast.ImportFrom(module=n.module, level=1, names=[
                                a for a in n.names if (a.asname or a.name) in public]))
        for node in exports:
            if name == 'asyncio' and isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') == '_attrs':
                for attr, sub in ast.literal_eval(node.value).items():
                    for key, item in modules.get('asyncio.' + sub, {}).items():
                        if key.split('.')[0] == attr:
                            modules[name][key] = dict(item, evidence='reexport', via='asyncio.' + sub + '.' + key)
            if name == 'uasyncio' and isinstance(node, ast.FunctionDef) and node.name == '__getattr__':
                for key, item in modules.get('asyncio', {}).items():
                    modules[name][key] = dict(item, evidence='reexport', via='asyncio.' + key)
            if isinstance(node, ast.ImportFrom) and node.module:
                other = (name + '.' if node.level else '') + node.module
                for alias in node.names:
                    local = alias.asname or alias.name
                    if local.startswith('_'):
                        continue
                    for key, item in list(modules.get(other, {}).items()):
                        head, _, tail = key.partition('.')
                        if head == alias.name or (alias.name == '*' and not head.startswith('_')):
                            dest = key if alias.name == '*' else local + ('.' + tail if tail else '')
                            modules[name].setdefault(dest, dict(item, evidence='reexport', via=other + '.' + key))


def export(out, data):
    (out / 'python-api.json').write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    with (out / 'api-review.csv').open('w', encoding='utf-8-sig', newline='') as fp:
        writer = csv.writer(fp)
        writer.writerow(['referenceOnly', 'signatures'])
        for key, signatures in data['referenceOnly'].items():
            writer.writerow([key, ' | '.join(signatures)])
    with (out / 'python-api.csv').open('w', encoding='utf-8-sig', newline='') as fp:
        writer = csv.writer(fp)
        writer.writerow(['module', 'origin', 'symbol', 'kind', 'evidence', 'signature', 'file', 'unresolvedImports', 'cArity'])
        for name, mod in data['modules'].items():
            for key, item in (mod['symbols'] or {'': {}}).items():
                writer.writerow([name, '+'.join(mod['origins']), key, item.get('kind'), item.get('evidence'),
                                 ' | '.join(item.get('signatures', [])), mod['file'],
                                 ', '.join(mod['unresolvedImports']), item.get('cArity')])
