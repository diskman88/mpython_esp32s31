# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

import ast
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from unittest.mock import patch

import build


class CatalogTest(unittest.TestCase):
    def test_programming_guide_is_scoped_to_selected_build(self):
        board = dict(id='OTHER', target='esp32s31', profile='standard', capabilities=[],
                     examples=[], guides=[], externalModules=[], capabilityBasis='source')

        def sections():
            return build.programming_guide(board, set(), set())

        self.assertEqual({r['topic'] for r in sections()}, {'general', 'accessories', 'troubleshooting'})
        board['capabilities'] = ['ai.face_recognition']
        self.assertNotIn('models', {r['topic'] for r in sections()})
        board['examples'] = [{'id': 'face_identity'}]
        self.assertEqual([r['example'] for r in sections() if 'example' in r], ['face_identity'])
        board['capabilityBasis'] = 'build'
        self.assertIn('audit', {r['topic'] for r in sections()})
        board['externalModules'] = [{'id': 'mfrc522'}]
        self.assertNotIn('I²C0', build.dump(build.programming_guide(board, set(), {'mpython.rfid.uid'})))
        invalid = [{'topic': 'general', 'zh_CN': '说明', 'en': 'Guide', 'requires': {'board': ['OTHER']}}]
        with self.assertRaises(build.jsonschema.ValidationError):
            build.validate(invalid, 'programmingGuide')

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

    def test_shared_module_selection_and_dependencies(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            manifest = base / 'manifest.py'
            def select(*files):
                manifest.write_text('freeze("$(ESP_VISION_ROOT)/modules/labplus", ' + repr(files) + ')\n')
            select('tinywebio.py')
            shared, _ = build.catalog.manifest_inputs(base)
            self.assertEqual(set(shared), {'tinywebio'})
            select('smart_home_mqtt.py')
            with self.assertRaisesRegex(ValueError, 'siot'):
                build.catalog.manifest_inputs(base)
            select('siot.py', 'smart_home_rules.py', 'smart_home_mqtt.py')
            with self.assertRaisesRegex(ValueError, 'umqtt.simple'):
                build.catalog.manifest_inputs(base)
            manifest.write_text(manifest.read_text() + 'require("umqtt.simple")\n')
            shared, _ = build.catalog.manifest_inputs(base)
            self.assertEqual(set(shared), {'siot', 'smart_home_rules', 'smart_home_mqtt'})

    def test_lpui_package_and_lazy_exports(self):
        base = build.ROOT / 'boards/LABPLUS_Z20'
        shared, libraries = build.catalog.manifest_inputs(base)
        self.assertTrue({'lpui.game', 'lpui.table'} <= libraries)
        root = shared['lpui']
        self.assertEqual(root.name, '__init__.py')
        trees = {'lpui': ast.parse(build.read(root))}
        modules = {'lpui': {}, 'lpui.table': {'Table': {}, 'Table.load_csv': {}, 'Internal': {}}}
        build.inventory.reexports(trees, modules, {'lpui.table': ['missing']})
        self.assertFalse(modules['lpui'])
        build.inventory.reexports(trees, modules)
        self.assertEqual(set(modules['lpui']), {'Table', 'Table.load_csv'})
        self.assertEqual(modules['lpui']['Table.load_csv']['via'], 'lpui.table.Table.load_csv')
        game = build.api_symbols('lpui.game', root.with_name('game.py'), {'lpui.core': root.with_name('core.py')})
        self.assertIn('GameView.invalidate', game)
        self.assertNotIn('Widget', game)
        api = build.api_symbols('lpui', build.ROOT / 'stubs/lpui.pyi')
        self.assertEqual(api['Table.value']['kind'], 'property')
        self.assertNotIn('cls', api['Animation.frames']['signatures'][0])

    def test_profile_and_private_scope(self):
        catalog = build.catalog
        board = dict(capabilities=['lcd', 'canvas', 'qr'], disabled=[])
        catalog.filter_profile(board, {'bindings': {'canvas': {'requires': ['lcd']},
                                                   'qr': {'requires': ['canvas']}}}, ['lcd'])
        self.assertEqual(board['capabilities'], [])
        with tempfile.TemporaryDirectory() as tmp:
            board = dict(capabilities=[], disabled=[], pins=[])
            config, definitions = catalog.settings(Path(tmp), board)
            self.assertIn('power.battery_voltage', definitions)
            self.assertNotIn('power.battery_voltage', config['hardware'])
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
            self.assertFalse({'lvgl_camera', 'face_identity_lcd'} &
                             {s.get('example') for s in board['programmingGuide']})
            self.assertNotIn('sensor', board['modules'])
            self.assertFalse({'camera', 'live_qr', 'motor', 'gyro', 'audio_wav', 'touch'} &
                             {e['id'] for e in board['examples']})
            self.assertFalse(any(g['id'] == 'camera-practice' or 'example:live_qr' in g['body']
                                 for g in board['guides']))
            self.assertFalse(any('sensor' in e['modules'] for e in board['examples']))
            self.assertFalse(any(p['capability'] == 'camera' for p in board['peripherals']))
            pack = build.board_pack(build.gen_mcp.build_pack('test'), board, build.wiki_topics())
            modules = {m['name']: m['symbols'] for m in pack['modules']}
            self.assertFalse(set(absent) & set(board['capabilities']))
            self.assertNotIn('lcd_touch', modules)
            self.assertIn('display', modules)
            self.assertIn('image', modules)
            self.assertFalse({'display', 'image', 'imageio'} & set(board['hiddenChapters']))
            chapters = build.api_chapters([board])
            self.assertTrue(chapters['image'])
            self.assertTrue(any('draw_' in item.get('code', '') for item in chapters['display']))
            self.assertNotIn('sensor.snapshot()', json.dumps(chapters['display']))
            names = {s['name'] for s in modules['mpython']}
            self.assertIn('accelerometer.get_x', names)
            self.assertNotIn('motor.set_speed', names)
            self.assertNotIn('MOTION.Gyroscope.get_x', names)
            audio = {s['name'] for s in modules['audio']}
            self.assertIn('play', audio)
            self.assertNotIn('readinto', audio)
            self.assertEqual(len(pack['examples']), len({e['path'] for e in pack['examples']}))
            self.assertEqual({e['id']: e['requires'] for e in pack['examples']},
                             {e['id']: e['requires'] for e in board['examples']})
            self.assertFalse(any('lcd_preview.py' in g['body'] or 'lvgl_camera.py' in g['body']
                                 for g in board['guides']))
            self.assertNotIn('sensor', modules)
            self.assertNotIn('wifi', names)
            self.assertNotIn('screen', names)
            self.assertIn('load', {s['name'] for s in modules['image']})
            self.assertIn('owner', {s['name'] for s in modules['display']})

    def test_reader_uses_board_programs_and_rejects_obsolete_references(self):
        archive = {'id': 'track_photos', 'code': 'print(42)', 'title': 'Track', 'requires': {}}
        board = dict(modules={'sensor': [], 'espdl': [], 'lvgl': []}, examples=[archive])
        chapters = build.api_chapters([board])
        text = json.dumps(chapters, ensure_ascii=False)
        for unavailable in ('/sdcard/', 'GPIO35', 'sensor.get_ipa', 'sensor.get_isp', 'face_identity',
                            'lvgl_controls', '0x810000', '0x710000', 'ESP32_P4X_EYE'):
            self.assertNotIn(unavailable, text)
        self.assertIn({'code': archive['code']}, chapters['espdl'])
        self.assertNotIn('print(42)', json.dumps(build.api_chapters([board, dict(board, examples=[])])))
        self.assertEqual(build.without_programs('Example example/unavailable.py\nKeep this.', set()), 'Keep this.')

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
        ids.add('lpui.Screen.update')
        build.catalog.derive(board, config, defs, ids, set(), [], inv)
        self.assertTrue({'network.mqtt.client', 'python.math', 'pin.pwm'} <= set(board['capabilities']))
        self.assertNotIn('bus.soft_i2c', board['capabilities'])
        build.connector_labels(board)
        self.assertNotIn('softI2c', board['ports']['GPIO42/43'])
        self.assertEqual(config['evidence']['network.tls']['unresolvedImports'], {'ssl': ['tls']})
        self.assertIn('display.lvgl', board['capabilities'])
        self.assertNotIn('display.lpui', board['capabilities'])
        modules['lpui'] = dict(unresolvedImports=[], symbols={
            key: dict(evidence='reexport') for key in ('Screen.update', 'Screen.grid', 'Page.add', 'Label', 'Button')
        })
        build.catalog.derive(board, config, defs, ids, set(), [], inv)
        self.assertIn('display.lpui', board['capabilities'])
        del modules['lpui']['symbols']['Screen.grid']
        del modules['lvgl_port']
        del modules['umqtt.simple']
        build.catalog.derive(board, config, defs, ids, set(), [], inv)
        self.assertNotIn('network.mqtt.client', board['capabilities'])
        self.assertNotIn('display.lvgl', board['capabilities'])
        self.assertNotIn('display.lpui', board['capabilities'])
        self.assertTrue({'graphics.canvas', 'graphics.qrcode'} <= set(board['capabilities']))
        del modules['image']['symbols']['Image.draw_qrcode']
        build.catalog.derive(board, config, defs, ids, set(), [], inv)
        self.assertIn('graphics.canvas', board['capabilities'])
        self.assertNotIn('graphics.qrcode', board['capabilities'])
        board['pins'] = []
        build.catalog.derive(board, config, defs, ids, set(), ['network.wifi'], inv)
        self.assertNotIn('pin.pwm', board['capabilities'])
        self.assertEqual(config['evidence']['network.wifi']['reason'], 'profile')

    def test_espdet_photo_models_and_labels(self):
        path = build.ROOT / 'example/03-Machine-Learning/00-ESP-DL/espdet_photo.py'
        config = {node.targets[0].id: ast.literal_eval(node.value)
                  for node in ast.parse(build.read(path)).body if isinstance(node, ast.Assign)
                  and isinstance(node.targets[0], ast.Name) and node.targets[0].id in ('TASK', 'MODELS')}
        self.assertIn(config['TASK'], config['MODELS'])
        root = build.ROOT / 'models/espdet/pico'
        self.assertEqual(set(config['MODELS']), {f.parent.name for f in root.glob('*/*.espdl')})
        for task, (filename, labels) in config['MODELS'].items():
            model = root / task / filename
            meta = build.load(model.with_suffix('.json'))
            self.assertEqual(model.stat().st_size, meta['sizeBytes'])
            self.assertEqual(list(labels), meta['labels'])
            self.assertEqual(meta['api'], 'espdl.ESPDet')

    def test_model_lesson_uses_only_available_examples(self):
        group = next(g for g in build.wiki_topics()['examples'] if g['id'] == 'inference')
        root = build.ROOT / 'boards/LABPLUS_LEDONG_MAX_S31/knowledge/guides'
        examples = [dict(id=e['id'], code=build.read(build.ROOT / e['path']))
                    for e in build.load(build.KNOWLEDGE / 'rules.json')['examples'] if e['id'] in group['items']
                    and 'LABPLUS_LEDONG_MAX_S31' in e['requires'].get('boards', ['LABPLUS_LEDONG_MAX_S31'])]
        for lang in ('zh_CN', 'en'):
            text = build.read(root / lang / (group['guide'] + '.md'))
            body, ids = build.guide_examples(text, examples, lang)
            self.assertEqual(ids, ['hand_photo', 'tf_sine'])
            self.assertIn('human_face_recognition/main/app_main.cpp', body)
            self.assertIn('example:espdet_face', body)
            for item in examples:
                if item['id'] not in ids:
                    self.assertIn('(example:' + item['id'] + ')', body)
            self.assertLess(body.index('det.detect(img)'), body.index('model.predict([fill])'))
            self.assertEqual(body.count('```python'), 2)
            for key in ids:
                selected = [e for e in examples if e['id'] == key]
                filtered, included = build.guide_examples(text, selected, lang)
                self.assertEqual(included, [key])
                self.assertEqual(filtered.count('```python'), 1)
                self.assertNotIn('```example', filtered)
            hidden, included = build.guide_examples(text, [], lang)
            self.assertFalse(included)
            self.assertNotIn('```', hidden)

    def test_selected_examples_require_board_hardware_bindings_and_accessories(self):
        keys = {'gas_threshold', 'ble_advertise', 'espnow_send', 'vision_stats', 'live_qr', 'mqtt_loopback'}
        items = [e for e in build.load(build.KNOWLEDGE / 'rules.json')['examples'] if e['id'] in keys]
        symbols = {s for e in items for s in e['requires']['symbols']}
        modules = {'time', 'bluetooth', 'espnow', 'network', 'binascii', 'image', 'gas', 'sensor', 'siot'}
        board = dict(id='LABPLUS_LEDONG_MAX_S31', target='esp32s31', hiddenModules=[],
                     capabilities={c for e in items for c in e['requires']['capabilities']},
                     externalModules=[dict(id='gas')])

        def available(device, compiled=modules):
            return {e['id'] for e in build.examples_for(device, 'standard', {'examples': items},
                                                        modules, symbols, compiled)}

        self.assertEqual(available(board), keys)
        self.assertFalse(available(dict(board, id='OTHER_S31')))
        self.assertEqual(available(dict(board, externalModules=[])), keys - {'gas_threshold'})
        self.assertEqual(available(board, modules - {'bluetooth', 'network'}),
                         {'gas_threshold', 'vision_stats', 'live_qr'})
        board['capabilities'].remove('camera')
        self.assertEqual(available(board), keys - {'live_qr'})
        symbols.remove('image.Image.get_statistics')
        self.assertNotIn('vision_stats', available(board))
        body = '## Radio\n[BLE](example:ble_advertise)\n## Vision\n[QR](example:live_qr)'
        self.assertEqual(build.filter_lesson_links(body, available(board), 'en').strip(), body.split('\n## Vision')[0])

    def test_inference_example_dependencies(self):
        group = next(g for g in build.wiki_topics()['examples'] if g['id'] == 'inference')
        examples = [e for e in build.load(build.KNOWLEDGE / 'rules.json')['examples'] if e['id'] in group['items']]
        modules = {'tflite', 'espdl', 'image', 'sensor', 'display', 'os', 'time', 'math', 'gc', 'struct'}
        symbols = {s for e in examples for s in e['requires']['symbols']}
        board = dict(id='LABPLUS_LEDONG_MAX_S31', target='esp32s31', hiddenModules=[],
                     capabilities={'ai.espdl', 'ai.face_recognition', 'ai.tflite', 'camera', 'display.lcd', 'storage.flash'})

        def available(compiled):
            return {e['id'] for e in build.examples_for(board, 'standard', {'examples': examples},
                                                        modules, symbols, compiled)}

        v2_only = {'v2_face_detect', 'v2_face_smooth'}
        self.assertEqual(available(modules), set(group['items']) - v2_only)
        with patch.dict(board, id='LABPLUS_LEDONG_V2_S3', capabilities=board['capabilities'] | {'runtime.thread'}):
            modules.update({'_thread', 'mpython'})
            self.assertEqual(available(modules) & v2_only, v2_only)
            self.assertNotIn('v2_face_smooth', available(modules - {'_thread'}))
        self.assertEqual(available(modules - {'espdl'}), {'tf_sine', 'tf_person', 'tf_curve'})
        self.assertTrue(all(e['requires']['files'] for e in examples))
        board['capabilities'].remove('camera')
        self.assertEqual(available(modules), {'tf_sine', 'hand_photo', 'tf_curve', 'pico_photo', 'track_photos', 'face_identity'})
        board['capabilities'].remove('ai.face_recognition')
        self.assertNotIn('face_identity', available(modules))
        board['capabilities'].remove('ai.tflite')
        self.assertEqual(available(modules), {'hand_photo', 'pico_photo', 'track_photos'})
        board['capabilities'].remove('ai.espdl')
        self.assertFalse(available(modules))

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

    def test_board_pin_map(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            pins = [dict(gpio=18), dict(gpio=0)]
            self.assertEqual(build.board_pin_map(base, pins), {})
            source = base / 'mpython.py'
            source.write_text('PIN_MAP = {"P0": 18, "P3": 0}\nraise RuntimeError()')
            self.assertEqual(build.board_pin_map(base, pins), {'P0': 18, 'P3': 0})
            self.assertEqual(pins[1]['labels'], ['P3'])
            for invalid in ('{"P0": 42}', '{"P0": 18, "P0": 0}', '{"0": 18}', '{"P1": False}'):
                source.write_text('PIN_MAP = ' + invalid)
                with self.assertRaises(ValueError):
                    build.board_pin_map(base, pins)

    def test_board_specific_i2c_route(self):
        def fixture(**route):
            pins = [dict(gpio=n, reserved=None, capabilities=['digital_in', 'digital_out']) for n in (3, 18)]
            port = dict(pins=['GPIO3', 'GPIO18'], roles=['a', 'b'], interfaces=['digital'])
            if route:
                port['i2cRoute'] = route
            return dict(pins=pins, connectors={'EXT': port})

        layout = fixture()
        build.i2c_routes(layout)
        self.assertNotIn('bus', layout['connectors']['EXT'])
        self.assertNotIn('i2c', layout['pins'][0]['capabilities'])
        route = dict(controller=0, scl=18, sda=3)
        layout = fixture(**route)
        build.i2c_routes(layout)
        self.assertEqual(layout['connectors']['EXT']['bus'], 'I2C0')
        self.assertEqual(layout['connectors']['EXT']['i2c'], dict(configurable=True, **route))
        for changes in ({'scl': 42}, {'scl': 3}, {'controller': True}, {'sda': -1}, {'softI2c': 'yes'}):
            with self.assertRaises(ValueError):
                build.i2c_routes(fixture(**(route | changes)))
        for changes in ({'reserved': 'button'}, {'capabilities': ['digital_in']}):
            layout = fixture(**route)
            layout['pins'][1].update(changes)
            with self.assertRaises(ValueError):
                build.i2c_routes(layout)
        layout = fixture(**route)
        layout['connectors']['fixed'] = dict(bus='I2C0', roles=['scl', 'sda'],
                                              pins=['GPIO3', 'GPIO18'], interfaces=['i2c'])
        with self.assertRaises(ValueError):
            build.i2c_routes(layout)

    def test_shared_audio_without_speech(self):
        path = build.ROOT / 'boards/LABPLUS_LEDONG_MAX_S31/knowledge/board.json'
        read = build.read

        def no_speech(file):
            text = read(file)
            if file.name == 'board.cmake':
                return text.replace('ESP_VISION_ENABLE_AUDIO_SPEECH ON', 'ESP_VISION_ENABLE_AUDIO_SPEECH OFF')
            return text

        with tempfile.TemporaryDirectory() as tmp, patch.object(build, 'read', no_speech):
            board = build.build_board(path, 'standard', build.load(build.KNOWLEDGE / 'rules.json'),
                                      Path(tmp), build.gen_mcp.extract_espvision())
        audio = {s['name'] for s in board['modules']['audio']}
        self.assertTrue({'play', 'record', 'loudness', 'readinto', 'write'} <= audio)
        self.assertFalse({'tts', 'sr', 'tts.generate', 'sr.init'} & audio)
        self.assertFalse({'audio.sr', 'audio.tts'} & set(board['capabilities']))

    def test_rfid_external_only(self):
        path = build.ROOT / 'boards/LABPLUS_LEDONG_MAX_S31/knowledge/board.json'
        load, read, catalog_read = build.load, build.read, build.catalog.read

        def no_onboard(file):
            data = load(file)
            if file == path.with_name('hardware.json'):
                data['peripherals'] = [d for d in data['peripherals'] if d['capability'] != 'rfid.mfrc522']
            return data

        def no_default(file):
            text = read(file)
            if file.name == 'boardconfig.h':
                return '\n'.join(line for line in text.splitlines() if 'ESP_VISION_RFID_ONBOARD_' not in line)
            return text

        def free_address(file):
            data = catalog_read(file)
            if file == path.with_name('modules.json'):
                data['occupiedAddresses']['I2C0'].remove(47)
            return data

        with tempfile.TemporaryDirectory() as tmp, patch.object(build, 'load', no_onboard), \
                patch.object(build, 'read', no_default), patch.object(build.catalog, 'read', free_address):
            board = build.build_board(path, 'standard', load(build.KNOWLEDGE / 'rules.json'),
                                      Path(tmp), build.gen_mcp.extract_espvision())
        sensor = next(m for m in board['externalModules'] if m['id'] == 'mfrc522')
        self.assertIn('I2C0-A', sensor['candidatePorts'])
        self.assertNotIn('rfid.mfrc522', board['capabilities'])
        self.assertEqual(next(f['status'] for f in board['features'] if f['id'] == 'rfid.mfrc522'), 'external')
        ids = {s['id'] for group in board['modules'].values() for s in group}
        self.assertIn('rfid.Reader.uid', ids)
        self.assertIn('rfid.Reader.wallet_balance', ids)
        self.assertFalse({'rfid.uid', 'rfid.init', 'mpython.rfid.uid'} & ids)
        self.assertNotIn('card', {e['id'] for e in board['examples']})

    def test_i2c_address_reserved(self):
        path = build.ROOT / 'boards/LABPLUS_LEDONG_MAX_S31/knowledge/board.json'
        original = build.catalog.read
        reservations = {'I2C0': [64]}

        def occupied(file):
            data = original(file)
            if file == path.with_name('modules.json'):
                for bus, addresses in reservations.items():
                    data['occupiedAddresses'].setdefault(bus, []).extend(addresses)
            return data

        with tempfile.TemporaryDirectory() as tmp, patch.object(build.catalog, 'read', occupied):
            board = build.build_board(path, 'standard', build.load(build.KNOWLEDGE / 'rules.json'),
                                      Path(tmp), build.gen_mcp.extract_espvision())
            sensor = next(m for m in board['externalModules'] if m['id'] == 'sht20')
            self.assertEqual(sensor['candidatePorts'], ['GPIO42/43', 'GPIO44/45', 'GPIO46/47'])
            self.assertNotIn('sht20_environment', {e['id'] for e in board['examples']})
            reservations['I2C1'] = [64]
            original_load = build.load

            def hardware_only(file):
                data = original_load(file)
                if file == path:
                    data['profiles']['standard']['exclude'].append('bus.soft_i2c')
                return data

            with patch.object(build, 'load', hardware_only):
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
            allowed = {e['code'].strip() for board in catalog['boards'] for e in board['examples']}
            for blocks in manual['chapters'].values():
                for block in blocks:
                    if 'code' in block:
                        self.assertIn(block['code'].strip(), allowed)
            self.assertTrue(any('PIN_MAP' in block.get('text', '')
                                for block in manual['chapters']['mpython']))
            b = next(b for b in catalog['boards'] if b['id'] == 'LABPLUS_LEDONG_MAX_S31' and b['profile'] == 'standard')
            for product in catalog['boards']:
                lessons = {e['id'] for e in product['examples'] if e['id'].startswith('lpui_')}
                expected = {'lpui_dashboard'}
                if product['id'] == 'LABPLUS_Z20':
                    expected.update(('lpui_game', 'lpui_sheet', 'lpui_player'))
                elif product['id'] == 'LABPLUS_LEDONG_MAX_S31':
                    expected.add('lpui_camera')
                self.assertEqual(lessons, expected)
            self.assertEqual((b['name'], b['nameEn']), ('乐动掌控Max', 'Ledong Max'))
            port = build.ROOT / 'boards' / b['id'] / 'port'
            self.assertEqual(build.load(port / 'board.json')['product'], b['nameEn'])
            self.assertIn(f'"ESP-VISION {b["nameEn"]}"', build.read(port / 'mpconfigboard.h'))
            folder = out / b['id'] / b['profile']
            with zipfile.ZipFile(folder / 'examples.zip') as archive:
                scripts = {Path(p).stem: archive.read(p).decode('utf8')
                           for p in archive.namelist() if p.endswith('.py')}
                self.assertEqual(scripts, {e['id']: e['code'] for e in b['examples']})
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
            self.assertFalse({'pins', 'ports', 'ledong_sensors', 'imu', 'magnetometer', 'light', 'shield', 'barometer'}
                             & b['modules'].keys())
            self.assertTrue({'motor.dc', 'power.battery_voltage'} <= set(b['capabilities']))
            self.assertTrue({'sc7u22', 'mmc5603', 'ltr308', 'spl06', 'stm8'} <= b['modules'].keys())
            self.assertNotIn('pins_remap_esp32', json.dumps(b))
            names = {s['id'] for group in b['modules'].values() for s in group}
            external = {m['id']: m for m in b['externalModules']}
            self.assertTrue({'sc7u22.SC7U22.read', 'mmc5603.MMC5603.read', 'ltr308.LTR308.read',
                             'spl06.SPL06.read', 'stm8.STM8.set_motor', 'stm8.STM8.battery_mv'} <= names)
            for key in ('gas', 'water_level', 'ir_obstacle', 'soil_humidity', 'thermistor'):
                self.assertEqual(external[key]['api'], 'machine.ADC.read_u16')
            reader = external['mfrc522']
            self.assertEqual(reader['source'], 'modules/py_rfid.c')
            self.assertEqual(reader['driverScope'], 'shared')
            self.assertEqual(reader['candidatePorts'], ['GPIO42/43', 'GPIO44/45', 'GPIO46/47'])
            self.assertIn('rfid.Reader.uid', names)
            self.assertIn('mpython.rfid.uid', names)
            self.assertIn('rfid.uid', names)
            self.assertEqual(external['servo']['source'], 'modules/labplus/servo.py')
            self.assertEqual(external['ws2812']['driverScope'], 'library')
            for key in ('sht20', 'bluebit-ultrasonic', 'ambient_light', 'forece', 'delvebit-force',
                        'solar', 'max30102', 'paj7620', 'apds9960', 'ledong_color', 'dc01',
                        'asrpro', 'hcsr04', 'ir-remote', 'pm25'):
                module = external[key]
                self.assertEqual(module['driverScope'], 'shared')
                self.assertEqual(module['source'], 'modules/labplus/' + module['api'].split('.')[0] + '.py')
                self.assertIsNone(module['adapter'])
            self.assertEqual(external['dht11']['status'], 'conditional')
            self.assertEqual(external['bluebit-ultrasonic']['candidatePorts'],
                             ['I2C0-A', 'I2C0-B', 'I2C0-C', 'GPIO42/43', 'GPIO44/45', 'GPIO46/47'])
            self.assertEqual(b['ports']['I2C0-A']['i2c'], dict(configurable=False, scl=24, sda=25))
            self.assertIn('I2C1 / SoftI2C SCL=GPIO42 SDA=GPIO43', b['product']['interfaces']['GPIO42/43'])
            self.assertIn('bluebit.SHT20.humidity', names)
            signatures = {s['id']: s['signatures'] for group in b['modules'].values() for s in group}
            self.assertEqual(signatures['mpython.i2c'], ['i2c() -> machine.I2C'])
            self.assertEqual(signatures['sht20.SHT20'], ['SHT20(i2c)'])
            self.assertEqual(signatures['bluebit.SHT20'], signatures['sht20.SHT20'])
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
                source = build.read(build.ROOT / example['path'])
                if example.get('modelStorage') == 'flash':
                    source = source.replace('/sdcard/', '/flash/')
                self.assertEqual(example['code'], source)
            self.assertTrue({'zh_CN', 'en'} <= {g['lang'] for g in b['guides']})
            standalone = build.load(folder / 'labplus.json')
            self.assertEqual(standalone['boards'][0]['programmingGuide'], b['programmingGuide'])
            # A guidance-only edit invalidates in-flight selections, even for the same firmware.
            old = catalog['snapshotVersion']
            b['programmingGuide'][0]['zh_CN'] += '。'
            updated = build.render_site(out, catalog['boards'], catalog['firmwareVersion'], catalog['sourceCommit'])
            self.assertNotEqual(updated, old)
            self.assertEqual(build.load(out / 'labplus.json')['snapshotVersion'], updated)

    def test_io_profile_filter(self):
        catalog = build.catalog
        modules = {k: catalog.read(catalog.COMMON / 'modules' / k / 'module.json')
                   for k in ('led', 'joystick', 'button')}
        defs = {name: {} for m in modules.values() for name in m['provides']}
        visible = {'machine.Pin.value', 'machine.PWM.duty_u16', 'machine.ADC.read_u16'}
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

    def test_board_device_methods_require_a_frozen_driver(self):
        import ast
        nodes = ast.parse('barometer = _BoardDevice("spl06", "SPL06")').body
        modules = {'mpython': {}}
        build.inventory.board_instances(nodes, modules, {})
        self.assertNotIn('barometer.read', modules['mpython'])
        modules['spl06'] = {'SPL06.read': dict(kind='method')}
        build.inventory.board_instances(nodes, modules, {'spl06': ['missing']})
        self.assertNotIn('barometer.read', modules['mpython'])
        build.inventory.board_instances(nodes, modules, {})
        self.assertEqual(modules['mpython']['barometer.read']['via'], 'spl06.SPL06.read')

    def test_invalid_path(self):
        with self.assertRaises(ValueError):
            build.inside(build.ROOT / 'example', '../CHANGELOG.md')


if __name__ == '__main__':
    unittest.main()
