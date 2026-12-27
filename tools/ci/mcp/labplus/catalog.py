# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
"""Join explicit board declarations with driver sources and the selected profile."""
import ast
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[4]
COMMON = ROOT / 'knowledge'
DRIVERS = ROOT / 'modules/labplus'
INTERFACES = {'analog': 'pin.analog', 'digital': 'pin.digital', 'pwm': 'pin.pwm',
              'uart': 'bus.uart', 'i2c': 'bus.i2c'}


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def manifest_inputs(base):
    shared, libraries = {}, set()
    for stmt in ast.parse((base / 'manifest.py').read_text(encoding='utf8')).body:
        if not isinstance(stmt, ast.Expr) or not isinstance(stmt.value, ast.Call):
            continue
        call = stmt.value
        name = getattr(call.func, 'id', None)
        if name == 'require':
            libraries.add(ast.literal_eval(call.args[0]))
        if name == 'package' and call.args and any(
                kw.arg == 'base_path' and getattr(kw.value, 'value', '') == '$(ESP_VISION_ROOT)/modules/labplus'
                for kw in call.keywords):
            package = ast.literal_eval(call.args[0])
            if not package.isidentifier() or not (DRIVERS / package / '__init__.py').is_file():
                raise ValueError(f'Invalid shared package: {package}')
            shared[package] = DRIVERS / package / '__init__.py'
            libraries.update(package + '.' + f.stem for f in (DRIVERS / package).glob('*.py')
                             if not f.stem.startswith('_'))
        if name == 'freeze' and getattr(call.args[0], 'value', '') == '$(ESP_VISION_ROOT)/modules/labplus':
            for file in ast.literal_eval(call.args[1]):
                if not re.fullmatch(r'\w+\.py', file) or not (DRIVERS / file).is_file():
                    raise ValueError(f'Invalid shared driver: {file}')
                shared[Path(file).stem] = DRIVERS / file
    for path in [*shared.values(), *base.glob('*.py')]:
        for node in ast.walk(ast.parse(path.read_text(encoding='utf8'))):
            if (isinstance(node, ast.Call) and getattr(node.func, 'id', '') == '_BoardDevice'
                    and node.args and isinstance(node.args[0], ast.Constant)):
                driver = node.args[0].value
                if driver not in shared:
                    raise ValueError(f'{path}: dependency missing from manifest: {driver}')
                continue
            if isinstance(node, ast.ImportFrom):
                names = [node.module] if node.module else []
            elif isinstance(node, ast.Import):
                names = [item.name for item in node.names]
            else:
                continue
            for name in names:
                if name not in shared and (name.startswith('_lp_') or (DRIVERS / (name + '.py')).is_file()):
                    raise ValueError(f'{path}: dependency missing from manifest: {name}')
                if name == 'umqtt.simple' and name not in libraries:
                    raise ValueError(f'{path}: missing require("umqtt.simple")')
    return shared, libraries


def settings(base, board):
    path = base / 'knowledge/hardware.json'
    if path.with_name('capabilities.json').exists():
        raise ValueError('Migrate board capability declarations to hardware.json')
    hw = read(path) if path.exists() else {}
    common = read(COMMON / 'capabilities/catalog.json')
    private = hw.get('private', {})
    if common.keys() & private.keys():
        raise ValueError('A private capability cannot replace a public definition')
    defs = {**common, **private}
    rules = read(COMMON / 'capabilities/rules.json')
    devices = dict(hw.get('hardware', {}))
    for dev in board.get('peripherals', []):
        key = dev['capability']
        if key in devices:
            raise ValueError(f'Duplicate hardware binding: {key}')
        devices[key] = dict(api=dev['api'], provider=dev['part'])
    absent = set(hw.get('absent', []))
    unsupported = set(hw.get('unsupported', []))
    if (devices.keys() & (absent | unsupported) or absent & unsupported
            or (devices.keys() | rules.keys() | absent | unsupported) - defs.keys()):
        raise ValueError('Unknown or conflicting hardware declarations')
    bindings = {**rules, **devices}
    for key, override in hw.get('overrides', {}).items():
        if key not in rules or key in devices:
            raise ValueError(f'Unknown or conflicting rule override: {key}')
        bindings[key] = {**rules[key], **override}
    pending = set(bindings)
    while pending:
        ready = {k for k in pending if not pending.intersection(bindings[k].get('requires', []))}
        if not ready:
            raise ValueError(f'Cyclic capability dependencies: {sorted(pending)}')
        pending -= ready
    for key, rule in bindings.items():
        if not set(rule.get('requires', [])) <= defs.keys():
            raise ValueError(f'{key}: unknown prerequisite')
    return dict(bindings=bindings, private=private, hardware=devices,
                absent=absent, unsupported=unsupported), defs


def build_evidence(inv):
    usable, symbols, issues = set(), set(), {}
    for name, module in inv['modules'].items():
        if module['unresolvedImports']:
            issues[name] = module['unresolvedImports']
            continue
        if module.get('file') in inv['missingSources']:
            issues[name] = ['source']
            continue
        usable.add(name)
        for key, member in module['symbols'].items():
            if member['evidence'] not in ('conditional', 'instance'):
                symbols.add(name + '.' + key)
    return usable, symbols, issues


def derive(board, config, definitions, ids, libraries, excluded, inv=None):
    if not set(excluded) <= definitions.keys():
        raise ValueError('Unknown profile exclusion')
    active, disabled = set(), set(config['absent'])
    evidence = {key: dict(reason='absent') for key in config['absent']}
    modules = libraries | {s.split('.')[0] for s in ids}
    symbols, issues = ids, {}
    if inv:
        modules, symbols, issues = build_evidence(inv)
    board['capabilityBasis'] = 'build' if inv else 'source'
    modes = {m for p in board['pins'] for m in p.get('capabilities', [])
             if not p['reserved'] or m == 'i2c'}
    if 'digital_out' in modes:
        modes.add('digital')
    if 'digital_in' in modes:
        modes.add('digital')
    for key, binding in config['bindings'].items():
        if key in disabled or key in config['unsupported']:
            continue
        if key not in config['hardware'] and not any(binding.get(k) for k in ('api','buildApi','interface')):
            raise ValueError(f'{key}: empty recognition rule')
        api = binding.get('api')
        interface = binding.get('interface')
        checks = binding.get('buildApi', [])
        evidence[key] = dict(hardware=key in config['hardware'], interface=interface,
                             symbols=([api] if api else []) + checks, libraries=binding.get('libraries', []))
        if interface and interface not in modes:
            disabled.add(key)
            evidence[key]['reason'] = 'interface'
            continue
        needs_native = checks and (set(binding.get('libraries', [])) - modules)
        # A manifest can declare the MQTT client without the optional SIoT adapter.
        declared_library = checks and binding.get('libraries') and not needs_native
        if not inv and (needs_native or not (declared_library or api or interface or key in config['hardware'])):
            evidence[key]['reason'] = 'needsBuild'
            continue
        missing = set(binding.get('libraries', [])) - modules
        if api and (api not in ids or api not in symbols):
            missing.add(api)
        if inv:
            missing.update(set(checks) - symbols)
        if missing:
            disabled.add(key)
            evidence[key].update(reason='missing', missing=sorted(missing))
            imports = {m: deps for m, deps in issues.items()
                       if any(s == m or s.startswith(m + '.') for s in missing)}
            if imports:
                evidence[key]['unresolvedImports'] = imports
            continue
        active.add(key)
    for key in excluded:
        disabled.add(key)
        evidence.setdefault(key, {})['reason'] = 'profile'
    board.update(capabilities=sorted(active), disabled=sorted(disabled))
    filter_profile(board, config, excluded)
    for key in active - set(board['capabilities']):
        evidence[key]['reason'] = 'profile' if key in excluded else 'prerequisite'
    config['evidence'] = evidence
    if inv:
        config['compiled'] = (modules, symbols)
    else:
        config.pop('compiled', None)


def filter_profile(board, config, excluded):
    active = set(board['capabilities']) - set(excluded)
    while True:
        missing = {key for key, binding in config.get('bindings', {}).items()
                   if key in active and not set(binding.get('requires', [])) <= active}
        if not missing:
            break
        active -= missing
    board['disabled'] = sorted(set(board['disabled']) | (set(board['capabilities']) - active))
    board['capabilities'] = sorted(active)


def module_requirements(base):
    """Gate the public adapter and its compatibility aliases using the same binding."""
    path = base / 'knowledge/modules.json'
    requirements = {}
    if not path.exists():
        return {}, {}
    data = read(path)
    if data.get('ledongModules'):
        data['modules'] = {**read(COMMON / 'ledong-bindings.json'), **data['modules']}
    modules = {p.parent.name: read(p) for p in (COMMON / 'modules').glob('*/module.json')}
    for key, binding in data['modules'].items():
        if key not in modules:
            raise ValueError(f'Unknown external module: {key}')
        m = modules[key]
        prefix = binding['api'].rsplit('.', 1)[0]
        requirements[prefix] = dict(capabilities=[INTERFACES[m['interface']], *binding.get('requires', [])],
                                    external=[{'delvebit': 'DelveBit 探究传感器（任选一个）', 'ledong_digits': '四位数码管（按芯片选型）'}.get(binding['driver'], m['name'])])
        if 'teachingApi' in binding:
            requirements[binding['teachingApi'].rsplit('.', 1)[0]] = requirements[prefix]
    return data, requirements


def attach(base, board, config, defs, shared, libraries, paths, visible, ids, data):
    ports = board.get('ports', data.get('ports', {}))
    pins = {p['port']: p for p in board['pins']}
    for key, port in ports.items():
        if (not port['pins'] or not set(port['pins']) <= pins.keys()
                or not set(port['interfaces']) <= INTERFACES.keys()
                or len(port['pins']) != len(set(port['pins']))):
            raise ValueError(f'{key}: invalid connector')
        if 'i2c' in port['interfaces']:
            if not port.get('bus') or len(port['pins']) != 2:
                raise ValueError(f'{key}: specify shared bus and two pins')
        if set(port['interfaces']) - {'i2c'} and any(pins[p]['reserved'] for p in port['pins']):
            raise ValueError(f'{key}: reserved GPIO')
    board['ports'] = ports
    board['occupiedAddresses'] = [f'{bus}:{addr}' for bus, addresses in data.get('occupiedAddresses', {}).items()
                                  for addr in addresses]
    board['externalModules'] = []
    enabled = set(board['capabilities'])
    compiled = config.get('compiled')
    if compiled:
        visible = visible & compiled[1]
    sources = {**paths, **shared}
    module_defs = {p.parent.name: read(p) for p in (COMMON / 'modules').glob('*/module.json')}
    for key, binding in data.get('modules', {}).items():
        m = module_defs[key]
        api, driver = binding['api'], binding['driver']
        interface = m['interface']
        if (key != m['id'] or not m['provides'] or not set(m['provides']) <= defs.keys()
                or not isinstance(binding['electricalVerified'], bool)
                or not isinstance(m['signals'], int) or m['signals'] < 1
                or ('address' in m and not (interface == 'i2c' and 0 <= m['address'] <= 127))):
            raise ValueError(f'{key}: invalid external module')
        if api not in ids:
            raise ValueError(f'{key}: unknown adapter API {api}')
        if driver not in sources and driver not in libraries:
            raise ValueError(f'{key}: driver not in manifest')
        candidates = [k for k, v in ports.items() if interface in v['interfaces']
                      and len(v['pins']) >= m['signals']]
        if m.get('signalModes') == ['adc', 'digital_out']:
            candidates = [k for k in candidates if any(
                x != y and 'adc' in pins[x]['capabilities'] and 'digital_out' in pins[y]['capabilities']
                for x in ports[k]['pins'] for y in ports[k]['pins'])]
        required = {INTERFACES[interface], *binding.get('requires', [])}
        if not required <= defs.keys() or not set(binding.get('libraries', [])) <= libraries:
            raise ValueError(f'{key}: unknown dependency')
        if interface == 'i2c':
            if 'fixedBus' in binding:
                candidates = [k for k in candidates if ports[k]['bus'] == binding['fixedBus']]
            addresses = [m['address']] if 'address' in m and not m.get('selectableAddress') else []
            for address in addresses + m.get('extraAddresses', []):
                candidates = [k for k in candidates if (ports[k].get('softI2c') and not m.get('hardwareI2cOnly'))
                              or f"{ports[k]['bus']}:{address}" not in board['occupiedAddresses']]
            # Prefer fixed sockets, then configurable pairs in native GPIO order.
            candidates.sort(key=lambda k: (ports[k].get('i2c', {}).get('configurable', False),
                                           ports[k].get('i2c', {}).get('scl', -1)))
        if not candidates:
            continue
        if compiled and not {driver, *binding.get('libraries', [])} <= compiled[0]:
            continue
        if not required <= enabled or api not in visible:
            continue
        scope = 'shared' if driver in shared else 'library' if driver in libraries else 'board'
        source = sources[driver] if scope != 'library' else None
        if scope == 'board' and source.suffix == '.pyi':
            implementation = base / (driver + '.py')
            if implementation.is_file():
                source = implementation
        source = source.relative_to(ROOT).as_posix() if source else driver
        if 'uartRouting' in binding:
            routing = binding['uartRouting']
            if interface != 'uart' or routing not in ('connector', 'gpio'):
                raise ValueError(f'{key}: invalid UART routing')
            m = dict(m, uartRouting=routing)
        adapter = api.split('.')[0]
        board['externalModules'].append(dict(
            **m, api=api, driver=driver, driverScope=scope, source=source,
            adapter=adapter if adapter != driver else None,
            candidatePorts=candidates, requires=sorted(required),
            status='supported' if binding['electricalVerified'] else 'conditional',
            electricalVerified=binding['electricalVerified']))
    attach_io(board, module_defs, defs, data.get('genericIO', {}), compiled[1] if compiled else None, pins)
    for module in board['externalModules']:
        for product in module.get('products', []):
            product['url'] = 'https://wiki.labplus.cn/src/products/ledong-module/' + product['path']
    board['features'] = []
    for key, feature in defs.items():
        binding = config.get('bindings', {}).get(key, {})
        providers = [m['id'] for m in board['externalModules'] if key in m['provides']]
        status = ('enabled' if key in enabled else 'disabled' if key in board['disabled']
                  else 'unsupported' if key in config.get('unsupported', [])
                  else 'external' if providers else 'unknown')
        api = binding.get('api')
        if status == 'enabled' and api and api not in visible:
            raise ValueError(f'{key}: missing API or library')
        if status == 'enabled' and board.get('capabilityBasis') == 'source':
            status = 'declared'
        board['features'].append(dict(
            id=key, name=feature['name'], category=feature['category'], status=status,
            scope='board' if key in config.get('private', {}) else 'common',
            basis=board.get('capabilityBasis', 'source'), live=False,
            evidence=config.get('evidence', {}).get(key, {}), device=binding.get('provider'),
            note=binding.get('note', ''), providers=providers,
            requires=binding.get('requires', []), api=api if status in ('enabled', 'declared') else None))


def attach_io(board, modules, defs, config, visible, pins):
    if config.get('enabled') is not True:
        return
    generic = {k: m for k, m in modules.items() if m.get('implementation', {}).get('type') == 'generic_io'}
    excluded = set(config.get('exclude', []))
    if excluded - generic.keys():
        raise ValueError('Unknown generic IO exclusion')
    profiles = {p.stem: read(p) for p in (COMMON / 'io_profiles').glob('*.json')}
    for key in sorted(generic.keys() - excluded):
        m = generic[key]
        profile = profiles[m['implementation']['profile']]
        signals = m['signals']
        if (key != m['id'] or not set(m['provides']) <= defs.keys()
                or len(profile['options']) != len(m['provides']) or not signals):
            raise ValueError(f'{key}: invalid generic IO definition')
        options = []
        for opt, capability in zip(profile['options'], m['provides']):
            interface, modes = opt['interface'], opt['modes']
            if len(modes) != len(signals) or len(set(modes)) != 1:
                raise ValueError(f'{key}: invalid IO channel count or mode')
            if (visible is not None and opt['api'] not in visible) or INTERFACES[interface] not in board['capabilities']:
                continue
            choices = {}
            for name, port in board['ports'].items():
                candidates = [p for p in port['pins'] if not pins[p]['reserved']
                              and modes[0] in pins[p].get('capabilities', [])]
                if interface in port['interfaces'] and len(candidates) >= len(signals):
                    choices[name] = candidates
            if choices:
                options.append(dict(opt, provides=capability, candidatePorts=list(choices), pinsByPort=choices,
                                    requires=[INTERFACES[interface]]))
        if not options:
            continue
        first = options[0]
        board['externalModules'].append(dict(
            m, options=options, api=first['api'], interface=first['interface'], requires=first['requires'],
            signals=len(signals), signalNames=signals, provides=[o['provides'] for o in options],
            candidatePorts=sorted({p for o in options for p in o['candidatePorts']}),
            driver='machine', driverScope='generic', source='machine',
            adapter=None, status='conditional', electricalVerified=False))
