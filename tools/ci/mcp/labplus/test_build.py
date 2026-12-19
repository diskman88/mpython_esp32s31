# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import build


class CatalogTest(unittest.TestCase):
    def test_conditions(self):
        board = dict(id='ONE', target='esp32s3', capabilities=['motor', 'audio'])
        req = dict(targets=['esp32s3', 'esp32s31'], boards=['ONE'], profiles=['std'],
                   capabilities=['motor', 'audio'], modules=['a'], symbols=['a.f'])
        matches = lambda b: build.matches(req, b, 'std', ['a'], ['a.f'])
        self.assertTrue(matches(board))
        self.assertFalse(matches(dict(board, id='TWO')))
        self.assertFalse(matches(dict(board, target='esp32p4')))
        self.assertFalse(matches(dict(board, capabilities=['motor'])))
        self.assertFalse(build.matches(req, board, 'std', [], ['a.f']))
        self.assertFalse(build.matches(req, board, 'std', ['a'], []))
        self.assertFalse(build.matches(req, board, 'lite', ['a'], ['a.f']))
        req['excludeBoards'] = ['ONE']
        self.assertFalse(matches(board))

    def test_local_stub(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            stub = base / 'knowledge' / 'stubs' / 'mpython.pyi'
            self.assertEqual(build.module_stub(base, 'mpython'), build.ROOT / 'stubs' / stub.name)
            stub.parent.mkdir(parents=True)
            stub.touch()
            self.assertEqual(build.module_stub(base, 'mpython'), stub)

    def test_profile_and_private_scope(self):
        catalog = build.catalog
        board = dict(capabilities=['lcd', 'canvas', 'qr'], disabled=[])
        catalog.filter_profile(board, {'bindings': {'canvas': {'requires': ['lcd']},
                                                   'qr': {'requires': ['canvas']}}}, ['lcd'])
        self.assertEqual(board['capabilities'], [])
        with tempfile.TemporaryDirectory() as tmp:
            board = dict(capabilities=[], disabled=[], pins=[])
            config, definitions = catalog.settings(Path(tmp), board)
            self.assertNotIn('ledong.shield', definitions)
            catalog.attach(Path(tmp), board, config, definitions, {}, set(), {}, set(), set(), {})
            self.assertFalse(board['externalModules'])
            self.assertTrue(all(f['status'] == 'unknown' for f in board['features']))

    def test_compiled_modules(self):
        inv = dict(modules={'audio': dict(symbols={'play': dict(evidence='native')}, unresolvedImports=[]),
                            'ssl': dict(symbols={}, unresolvedImports=['tls'])}, missingSources=[])
        board = dict(modules={})
        for name in ['audio.play', 'audio.record', 'ssl.wrap_socket', 'sensor.snapshot']:
            mod, key = name.split('.')
            board['modules'].setdefault(mod, []).append(dict(id=name, name=key, signatures=[]))
        build.compiled_modules(board, inv, build.catalog.build_evidence(inv)[0])
        self.assertEqual(list(board['modules']), ['audio'])
        self.assertEqual([s['name'] for s in board['modules']['audio']], ['play'])
        self.assertEqual(set(inv['referenceOnly']), {'audio.record', 'ssl.wrap_socket', 'sensor.snapshot'})
        self.assertIn('ssl', inv['modules'])

    def test_board_with_fewer_peripherals(self):
        path = build.ROOT / 'boards/LABPLUS_LEDONG_MAX_S31/knowledge/board.json'
        original = build.load

        absent = ['camera', 'display.touch', 'motor.dc', 'sensor.gyroscope', 'audio.record']

        def fewer_devices(file):
            data = original(file)
            if Path(file) == path.with_name('hardware.json'):
                data['peripherals'] = [p for p in data['peripherals'] if p['capability'] not in absent]
                data['absent'].extend(absent)
            return data

        with (tempfile.TemporaryDirectory() as tmp, patch.object(build, 'load', fewer_devices),
              patch.object(build.catalog, 'read', fewer_devices)):
            board = build.build_board(path, 'standard', original(build.KNOWLEDGE / 'rules.json'),
                                      Path(tmp), build.gen_mcp.extract_espvision())
            self.assertNotIn('camera', board['capabilities'])
            self.assertNotIn('sensor', board['modules'])
            self.assertFalse(any('sensor' in e['modules'] for e in board['examples']))
            self.assertFalse(any(p['capability'] == 'camera' for p in board['peripherals']))
            pack = build.board_pack(build.gen_mcp.build_pack('test'), board, build.wiki_topics())
            modules = {m['name']: m['symbols'] for m in pack['modules']}
            self.assertFalse(set(absent) & set(board['capabilities']))
            self.assertNotIn('lcd_touch', modules)
            self.assertIn('display', modules)
            self.assertIn('image', modules)
            self.assertIn('display', board['hiddenChapters'])
            names = {s['name'] for s in modules['mpython']}
            self.assertIn('accelerometer.get_x', names)
            self.assertNotIn('motor.set_speed', names)
            self.assertNotIn('MOTION.Gyroscope.get_x', names)
            audio = {s['name'] for s in modules['audio']}
            self.assertIn('play', audio)
            self.assertNotIn('readinto', audio)
            self.assertEqual(len(pack['examples']), len({e['path'] for e in pack['examples']}))
            self.assertNotIn('sensor', modules)
            self.assertNotIn('wifi', names)
            self.assertNotIn('screen', names)
            self.assertIn('load', {s['name'] for s in modules['image']})
            self.assertIn('owner', {s['name'] for s in modules['display']})

    def test_general_apis_without_educore(self):
        path = build.ROOT / 'boards/LABPLUS_LEDONG_MAX_S31/knowledge/board.json'
        original = build.load

        def exclude_educore(file):
            data = original(file)
            if file == path:
                data['profiles']['standard']['exclude'].append('education.educore')
            return data

        with tempfile.TemporaryDirectory() as tmp, patch.object(build, 'load', exclude_educore):
            board = build.build_board(path, 'standard', original(build.KNOWLEDGE / 'rules.json'),
                                      Path(tmp), build.gen_mcp.extract_espvision())
            self.assertNotIn('educore', board['modules'])
            self.assertFalse(any('educore' in e['modules'] for e in board['examples']))
            self.assertTrue({'qr', 'dht11_environment', 'ws2812_pixel'} <= {e['id'] for e in board['examples']})
            self.assertTrue({'dht11', 'ws2812', 'ds18b20', 'delvebit-force'} <=
                            {m['id'] for m in board['externalModules']})
            mqtt = next(f for f in board['features'] if f['id'] == 'network.mqtt.client')
            self.assertEqual(mqtt['api'], 'siot.MqttClient.connect')

    def test_derived_features_and_dependency_failures(self):
        base = build.ROOT / 'boards/LABPLUS_LEDONG_MAX_S31'
        board = build.board_spec(base / 'knowledge/board.json')
        board['pins'] = build.pinout(base, board)
        config, defs = build.catalog.settings(base, board)
        modules = {}
        ids = {'siot.MqttClient.connect', 'display.Display.write',
               'image.Image.draw_string_utf8', 'image.Image.draw_qrcode'}
        for name in [*ids, 'network.WLAN.connect',
                     'umqtt.simple.MQTTClient.connect', 'math.sqrt', 'machine.PWM', 'ssl.SSLContext',
                     'lvgl.label', 'lvgl.screen_active', 'lvgl_port.init', 'lvgl_port.deinit']:
            module, key = ('umqtt.simple', 'MQTTClient.connect') if name.startswith('umqtt.') else name.split('.', 1)
            modules.setdefault(module, dict(symbols={}, unresolvedImports=[]))['symbols'][key] = dict(evidence='native')
        inv = dict(modules=modules, missingSources=[])
        modules['ssl']['unresolvedImports'] = ['tls']
        build.catalog.derive(board, config, defs, ids, set(), [], inv)
        self.assertTrue({'network.mqtt.client', 'python.math', 'pin.pwm'} <= set(board['capabilities']))
        self.assertEqual(config['evidence']['network.tls']['unresolvedImports'], {'ssl': ['tls']})
        self.assertIn('display.lvgl', board['capabilities'])
        del modules['lvgl_port']
        del modules['umqtt.simple']
        build.catalog.derive(board, config, defs, ids, set(), [], inv)
        self.assertNotIn('network.mqtt.client', board['capabilities'])
        self.assertNotIn('display.lvgl', board['capabilities'])
        self.assertTrue({'graphics.canvas', 'graphics.qrcode'} <= set(board['capabilities']))
        del modules['image']['symbols']['Image.draw_qrcode']
        build.catalog.derive(board, config, defs, ids, set(), [], inv)
        self.assertIn('graphics.canvas', board['capabilities'])
        self.assertNotIn('graphics.qrcode', board['capabilities'])
        board['pins'] = []
        build.catalog.derive(board, config, defs, ids, set(), ['network.wifi'], inv)
        self.assertNotIn('pin.pwm', board['capabilities'])
        self.assertEqual(config['evidence']['network.wifi']['reason'], 'profile')

    def test_lvgl_examples_require_their_generated_bindings(self):
        examples = [e for e in build.load(build.KNOWLEDGE / 'rules.json')['examples']
                    if e['id'] in ('lvgl_camera', 'lvgl_controls', 'lvgl_preview')]
        board = dict(id='LABPLUS_LEDONG_MAX_S31', target='esp32s31', hiddenModules=[],
                     capabilities={'camera', 'display.touch', 'display.lcd', 'display.lvgl'})
        modules = {'time', 'lvgl', 'lvgl_port', 'sensor'}
        symbols = {s for e in examples for s in e['requires']['symbols']}

        def available(members):
            return {item['id'] for item in build.examples_for(board, 'standard', {'examples': examples},
                                                             modules, members, modules)}

        self.assertEqual(available(symbols), {'lvgl_controls', 'lvgl_camera', 'lvgl_preview'})
        self.assertEqual(available(symbols - {'lvgl_port.flush'}), {'lvgl_controls', 'lvgl_camera'})
        self.assertEqual(available(symbols - {'lvgl.canvas.set_buffer'}), {'lvgl_controls', 'lvgl_preview'})
        self.assertEqual(available(symbols - {'lvgl.button'}), {'lvgl_camera', 'lvgl_preview'})
        self.assertFalse(available(symbols - {'lvgl_port.deinit'}))
        board['capabilities'].remove('display.lvgl')
        self.assertFalse(available(symbols))

    def test_i2c_address_reserved(self):
        path = build.ROOT / 'boards/LABPLUS_LEDONG_MAX_S31/knowledge/board.json'
        original = build.catalog.read

        def occupied(file):
            data = original(file)
            if file == path.with_name('modules.json'):
                data['occupiedAddresses']['I2C0'].append(64)
            return data

        with tempfile.TemporaryDirectory() as tmp, patch.object(build.catalog, 'read', occupied):
            board = build.build_board(path, 'standard', build.load(build.KNOWLEDGE / 'rules.json'),
                                      Path(tmp), build.gen_mcp.extract_espvision())
            self.assertNotIn('sht20', {m['id'] for m in board['externalModules']})
            self.assertNotIn('sht20_environment', {e['id'] for e in board['examples']})

    def test_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            folder = base / 'knowledge'
            folder.mkdir()
            (folder / 'test.pdf').write_bytes(b'%PDF-1.7')
            (folder / 'private.pdf').write_bytes(b'%PDF-private')
            photo = folder / 'front.png'
            photo.write_bytes(b'photo')
            spec = dict(photos=[{'file': 'front.png'}], resources=[{'file': 'test.pdf'}])
            build.materials(base, spec, base)
            self.assertEqual((base / spec['photos'][0]['file']).read_bytes(), b'photo')
            self.assertEqual(len(list((base / 'assets').iterdir())), 2)
            (folder / 'board.step').write_bytes(b'ISO-10303-21;')
            model = dict(resources=[dict(kind='model', file='board.step')])
            build.materials(base, model, base)
            self.assertTrue((base / model['resources'][0]['url']).is_file())
            with self.assertRaises(ValueError):
                build.materials(base, dict(resources=[dict(kind='model', file='test.pdf')]), base)
            for bad in ['../test.pdf', 'bad.exe', 'missing.pdf']:
                with self.assertRaises(ValueError):
                    build.copy_asset(folder, bad, base, {'.pdf'})

    def test_catalog(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            build.generate(out, 'test-1')
            catalog = build.load(out / 'labplus.json')
            html = build.read(out / 'index.html')
            raw = html.split('id="catalog">')[1].split('</script>')[0]
            self.assertEqual(catalog, json.loads(raw))
            self.assertNotIn('apiChapters', catalog)
            manual = json.loads(html.split('id="reader">')[1].split('</script>')[0])
            self.assertTrue(any('sensor.snapshot()' in block.get('code', '')
                                for block in manual['chapters']['sensor']))
            self.assertTrue(any('MPythonPin' in block.get('text', '')
                                for block in manual['chapters']['mpython']))
            b = next(b for b in catalog['boards'] if b['id'] == 'LABPLUS_LEDONG_MAX_S31' and b['profile'] == 'standard')
            folder = out / b['id'] / b['profile']
            self.assertEqual(build.load(folder / 'capabilities.json')['features'], b['features'])
            self.assertEqual(build.load(folder / 'external-modules.json')['externalModules'], b['externalModules'])
            self.assertIn('data-directory="local"', build.read(folder / 'index.html'))
            self.assertEqual(b['capabilityBasis'], 'source')
            topics = catalog['wikiTopics']
            module_keys = {k for g in topics['modules'] for k in g['items']}
            example_keys = {k for g in topics['examples'] for k in g['items']}
            self.assertTrue({'builtins', 'math', 'machine'} <= module_keys)
            self.assertFalse(set(b['modules']) - module_keys)
            sources = {s['id'] for s in topics['sources']}
            self.assertEqual(sources, {'micropython', 'esp-vision', 'labplus', 'third-party', 'teaching'})
            mapping = {k: g['source'] for g in topics['modules'] for k in g['items']}
            for key, source in [('machine', 'micropython'), ('sensor', 'esp-vision'), ('mpython', 'labplus'),
                                ('umqtt.simple', 'third-party'), ('lvgl', 'third-party'), ('educore', 'teaching')]:
                self.assertEqual(mapping[key], source)
            self.assertEqual([k for k, v in mapping.items() if v == 'teaching'], ['educore'])
            self.assertFalse({('io:' + e['moduleId'] if e.get('moduleId') else e['id'])
                              for e in b['examples']} - example_keys)
            pins = {p['port']: p for p in b['pins']}
            self.assertEqual((pins['GPIO42']['gpio'], pins['GPIO42']['analog']), (42, 'ADC1_CH0'))
            self.assertEqual(pins['GPIO47']['analog'], 'ADC1_CH5')
            self.assertEqual(pins['GPIO24']['pwm'], '—')
            self.assertEqual(b['resolution'], [480, 854])
            self.assertFalse({'pins', 'ports'} & b['modules'].keys())
            self.assertNotIn('pins_remap_esp32', json.dumps(b))
            names = {s['id'] for group in b['modules'].values() for s in group}
            external = {m['id']: m for m in b['externalModules']}
            self.assertEqual(external['servo']['source'], 'boards/LABPLUS_LEDONG_MAX_S31/servo.py')
            self.assertEqual(external['ws2812']['driverScope'], 'library')
            self.assertEqual(external['sht20']['driverScope'], 'shared')
            self.assertEqual(external['dht11']['status'], 'conditional')
            self.assertEqual(external['bluebit-ultrasonic']['candidatePorts'], ['I2C0-A', 'I2C0-B', 'I2C0-C'])
            self.assertIn('bluebit.SHT20.humidity', names)
            self.assertIn('bluebit.Ultrasonic.distance', names)
            self.assertIn('bluebit.GasSensor.detect', names)
            self.assertFalse(any(n.startswith('_lp_') for n in names))
            self.assertIn('mpython.motor.set_speed', names)
            self.assertIn('mpython.accelerometer.get_z', names)
            self.assertIn('educore.mqttclient.connect', names)
            self.assertNotIn('mpython._Motor.set_speed', names)
            self.assertIn('image.Image.draw_qrcode', names)
            self.assertFalse({'lv_gui', 'gui', 'lv_oled', 'adafruit_miniqr', 'touch_lcd', 'framebuf'} & set(b['modules']))
            for example in b['examples']:
                self.assertEqual(example['code'], build.read(build.ROOT / example['path']))
            self.assertTrue({'zh_CN', 'en'} <= {g['lang'] for g in b['guides']})

    def test_io_profile_filter(self):
        catalog = build.catalog
        modules = {k: catalog.read(catalog.COMMON / 'modules' / k / 'module.json')
                   for k in ('led', 'joystick', 'button')}
        defs = {name: {} for m in modules.values() for name in m['provides']}
        visible = {'labplus_io.' + api for api in ('DigitalInput.read', 'DigitalOutput.off',
                                                  'PWMOutput.write', 'DualAnalogInput.read')}
        board = dict(ports={'GPIO42/43': dict(pins=['GPIO42', 'GPIO43'], interfaces=['analog', 'digital', 'pwm'])},
                     capabilities=['pin.analog', 'pin.digital'], externalModules=[])
        pins = {p: dict(reserved=None, capabilities=modes) for p, modes in
                [('GPIO42', ['adc', 'digital_in', 'pwm']), ('GPIO43', ['digital_out'])]}
        catalog.attach_io(board, modules, defs, {}, visible, pins)
        self.assertFalse(board['externalModules'])
        catalog.attach_io(board, modules, defs, dict(enabled=True, exclude=['button']), visible, pins)
        led, = board['externalModules']
        self.assertEqual(led['provides'], ['lighting.led'])
        self.assertEqual(led['options'][0]['pinsByPort'], {'GPIO42/43': ['GPIO43']})

    def test_inventory_export_tables(self):
        header = 'MP_ROM_QSTR(MP_QSTR_builtins), MP_ROM_PTR(&builtin_module)'
        data = """
        const mp_obj_module_t builtin_module = { .globals = &globals_dict };
        const mp_obj_dict_t globals_dict = { .table = exports };
        const mp_rom_map_elem_t exports[] = {{MP_QSTR_list, &list_type}};
        const mp_obj_type_t list_type = { .slot_index_locals_dict = 1, .slots = { &methods } }
        # 52 "objlist.c"
        ;
        const mp_obj_dict_t methods = { .used = 1, .table = shared + 1 };
        const mp_rom_map_elem_t shared[] = {{MP_QSTR_other, &fn}, {MP_QSTR_append, &fn}, {MP_QSTR_skip, &fn}};
        const mp_obj_fun_builtin_fixed_t fn = { .base = { .type = &mp_type_fun_builtin_2 } };
        """
        result = build.inventory.native(header, data)['builtins']
        self.assertEqual(set(result), {'list', 'list.append'})
        self.assertEqual(result['list.append']['cArity'], 2)
        with self.assertRaises(ValueError):
            build.inventory.native(header, '')

    def test_inventory_python(self):
        import ast
        inventory = build.inventory
        self.assertEqual(inventory.frozen_files('// - frozen file name: pkg/module.py'), ['pkg/module.py'])
        tree = ast.parse('class Sensor:\n def __init__(self): self.value = 1\nif enabled:\n def read(): pass')
        entries = {}
        inventory.collect(tree.body, entries)
        self.assertEqual(entries['read']['evidence'], 'conditional')
        self.assertIn('Sensor.value', entries)
        modules = {'a': entries, 'b': {}}
        inventory.reexports({'b': ast.parse('from a import Sensor as Meter')}, modules)
        self.assertEqual(modules['b']['Meter.value']['via'], 'a.Sensor.value')

    def test_invalid_path(self):
        with self.assertRaises(ValueError):
            build.inside(build.ROOT / 'example', '../CHANGELOG.md')


if __name__ == '__main__':
    unittest.main()
