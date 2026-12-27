// SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
// SPDX-License-Identifier: Apache-2.0
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import assert from 'node:assert/strict'
import { Client } from '@modelcontextprotocol/sdk/client/index.js'
import { once } from 'node:events'
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js'
import { StdioClientTransport } from '@modelcontextprotocol/sdk/client/stdio.js'
import { InMemoryTransport } from '@modelcontextprotocol/sdk/inMemory.js'
import { createLabplus } from './labplus.mjs'
import { labplusHttp } from './labplus-http.mjs'

const path = process.argv[2]
const pack = JSON.parse(readFileSync(path, 'utf8'))
const firmwareVersion = pack.firmwareVersion
const board = 'LABPLUS_LEDONG_MAX_S31'
const select = { firmwareVersion, board: pack.boards[0].id }
const client = () => new Client({ name: 'labplus-test', version: '1.0.0' })
const c = client()
function call(c, name, args, error = false) {
  return c.callTool({ name, arguments: args }).then(r => {
    assert.equal(!!r.isError, error, name)
    return JSON.parse(r.content[0].text)
  })
}
try {
  const script = fileURLToPath(new URL('labplus.mjs', import.meta.url))
  await c.connect(new StdioClientTransport({ command: process.execPath, args: [script, path] }))
  const versions = await call(c, 'list_firmware_versions', {})
  assert.deepEqual(versions.firmwareVersions, [firmwareVersion])
  const ask = async (name, args) => (await call(c, name, { ...select, ...args })).result
  for (const b of pack.boards) {
    if (b.capabilities.includes('display.lpui')) {
      const get = async (name, args) => (await call(c, name, { board:b.id, profile:b.profile, firmwareVersion, ...args })).result
      const ids = (await get('list_examples', { module:'lpui' })).map(e => e.id)
      assert.ok(ids.includes('lpui_dashboard'))
      assert.equal((await get('get_api', { query:'lpui.Screen.update' })).id, 'lpui.Screen.update')
      const search = (query, kind) => get('search_knowledge', {query, kind})
      assert.equal((await search('lpui.Screen.update'))[0].id, 'lpui.Screen.update')
      if (ids.includes('lpui_sheet')) assert.equal((await search('Excel editor', 'example'))[0].id, 'lpui_sheet')
      if (ids.includes('lpui_player')) assert.equal((await search('我想做个听歌的播放器', 'example'))[0].id, 'lpui_player')
      if (!b.capabilities.includes('camera')) {
        assert.ok(!(await search('相机实时取景', 'example')).some(e => e.id === 'lpui_camera'))
      }
      for (const lang of ['zh_CN', 'en']) {
        const advice = await get('get_programming_guide', { lang, topics:['lpui'] })
        assert.deepEqual(advice.sections.map(s => s.example).sort(), [...ids].sort())
        const guide = await get('get_concept', { topic:'lpui', lang })
        assert.match(guide.body, /screen\.grid/)
        if (!b.capabilities.includes('camera')) assert.doesNotMatch(guide.body, /CameraView/)
      }
      for (const scene of ids) {
        const plan = await get('plan_display', { scene, active:'lvgl', uses:['lvgl'] })
        assert.deepEqual([plan.owner, plan.action, plan.example, plan.conflicts], ['display', 'switch', scene, ['lvgl']])
        assert.match((await get('get_example', { query:scene })).code, /import lpui as ui/)
      }
      if (!b.capabilities.includes('camera')) {
        assert.equal((await get('plan_display', { scene:'lpui_camera' })).available, false)
        assert.equal((await get('get_api', { query:'lpui.CameraView' })).available, false)
      }
    }
    if (b.examples.some(e => e.id === 'mpython_iot_check')) {
      const target = { board:b.id, profile:b.profile, firmwareVersion }
      for (const lang of ['zh_CN', 'en']) {
        const guide = (await call(c, 'get_concept', {...target, lang, topic:'mpython-iot'})).result
        assert.match(guide.body, /iot\.mpython\.cn/)
        const advice = (await call(c, 'get_programming_guide', {...target, lang, topics:['network']})).result
        assert.ok(advice.sections.some(s => s.concept === 'mpython-iot' && s.example === 'mpython_iot_check'))
      }
    }
    const accessory = b.externalModules.find(m => m.id === 'k230')
    if (b.inventory && !b.inventory.modules.k230) {
      assert.ok(!accessory && !b.guides.some(g => g.id === 'k230'))
      assert.ok(!b.examples.some(e => e.id.startsWith('k230_')))
      continue
    }
    if (!['LABPLUS_LEDONG_MAX_S31','LABPLUS_Z20','LABPLUS_MPYTHON_V3_S3','LABPLUS_LEDONG_V2_S3'].includes(b.id)) continue
    const get = async (name, args) => (await call(c, name, { board:b.id, profile:b.profile, firmwareVersion, ...args })).result
    assert.equal(accessory.driverScope, 'shared')
    const routes = async args => (await get('find_available_ports', { id:'k230', ...args })).uartRoutes
    const ledongV2 = b.id === 'LABPLUS_LEDONG_V2_S3'
    const socket = ledongV2 || b.id === 'LABPLUS_LEDONG_MAX_S31'
    assert.equal(accessory.uartRouting, socket ? 'connector' : 'gpio')
    assert.equal((await routes({tx:'P0',rx:'P3'})).length, socket ? 0 : 1)
    assert.equal((await routes({tx:'P0',rx:b.pinMap.P0})).length, 0)
    assert.equal((await routes({tx:'P5',rx:'P1'})).length, 0)
    assert.equal((await routes({tx:'P0',rx:'P1',occupiedPins:['P1']})).length, 0)
    if (socket) assert.equal((await routes({})).length, ledongV2 ? 4 : 3)
    if (ledongV2) {
      assert.equal((await routes({tx:'P8',rx:'P9'})).length, 1)
      for (const query of ['乐动掌控V2','乐动掌控2.0','乐动掌控二代']) {
        const rows = await call(c, 'list_boards', {firmwareVersion, query})
        assert.deepEqual(rows.map(r=>r.board), [b.id])
        assert.equal((await get('search_docs', {query}))[0].id, b.id)
      }
      for (const [pin,gpio] of [['P7',16],['P8',8],['P9',9],['P16',47]]) {
        assert.equal((await get('resolve_pin',{pin})).gpio,gpio)
      }
      for (const query of ['mpython.touch_keys','mpython.motor.set_speed','mpython.battery.voltage']) {
        assert.equal((await get('get_api',{query})).id,query)
      }
      assert.equal((await get('get_api',{query:'lcd_touch.Touch.read'})).available,false)
      if (b.inventory) {
        assert.equal((await get('plan_display',{scene:'widgets'})).example,'v2_lvgl_buttons')
        assert.equal((await get('plan_display',{scene:'camera'})).example,'v2_camera')
      }
    }
    const find = args => get('find_available_ports', {id:'k230', ...args})
    assert.deepEqual((await find({})).askUserFor, socket ? undefined : ['tx','rx'])
    assert.deepEqual((await find({tx:'P0'})).askUserFor, socket ? undefined : ['rx'])
    assert.deepEqual((await find({rx:'P1'})).askUserFor, socket ? undefined : ['tx'])
    assert.equal((await find({tx:'P0',rx:'P1'})).askUserFor, undefined)
    for (const lang of ['zh_CN','en']) {
      const guide = await get('get_programming_guide', {lang})
      const prompt = lang === 'zh_CN' ? '摄像头 RX 接主控哪个引脚' : 'ask which host TX pin'
      assert.equal(guide.sections.some(s=>s.text.includes(prompt)), !socket)
    }
    for (const [tx,rx] of socket ? [['P0','P1'],['P2','P3'],['P6','P4']] : [['P4','P9'],['P1','P0']]) {
      const [route] = await routes({tx,rx})
      assert.deepEqual([route.tx,route.rx],[b.pinMap[tx],b.pinMap[rx]])
      const placement = { id:'k230', port:route.port }
      assert.equal((await get('check_module_compatibility',placement)).status,'conditional')
      assert.equal((await get('check_module_compatibility',{...placement,occupiedPins:[tx]})).status,'conflict')
    }
    assert.deepEqual(b.guides.filter(g => g.id === 'k230').map(g => g.lang).sort(), ['en','zh_CN'])
    for (const id of ['AI摄像头4.0','K230版AI摄像头','K230D AI摄像头','AI摄像头','4.0','K230','K230D']) {
      assert.equal((await get('get_external_module',{id})).driver,'k230')
      assert.ok((await get('search_docs',{query:id})).some(item => item.id === 'k230'))
    }
    assert.equal((await get('get_external_module',{id:'labplus-ai/k230d/4.0'})).camera.processor,'K230D')
    assert.equal((await get('get_api',{query:'k230.K230.read'})).id,'k230.K230.read')
    assert.match((await get('get_example',{query:'k230_qrcode'})).code,/from k230 import K230/)
    for (const query of ['k230_qrcode','k230_face','k230_people','k230_gesture','k230_objects','k230_face_modes','k230_lab','k230_model']) {
      const sample = await get('get_example', { query })
      assert.ok(sample.code.includes('PIN_MAP["P0"]') && sample.code.includes('PIN_MAP["P1"]'))
    }
  }
  const v3 = pack.boards.find(b => b.id === 'LABPLUS_MPYTHON_V3_S3')
  if (v3) {
    const get = async (name, args) => (await call(c, name, { board:v3.id, firmwareVersion, ...args })).result
    for (const query of ['掌控板3.0', '掌控板V3', 'mpython_v3', 'mpython v3']) {
      const rows = await call(c, 'list_boards', { firmwareVersion, query })
      assert.deepEqual(rows.map(r => r.board), [v3.id])
      assert.equal((await get('search_docs', { query }))[0].id, v3.id)
    }
    for (const [pin, gpio] of [['P7', 8], ['P10', 6], ['P12', 21]]) {
      const contact = await get('resolve_pin', { pin })
      assert.equal(contact.gpio, gpio)
      assert.ok(contact.reserved)
    }
    for (const query of ['mpython.rgb.write', 'mpython.sound.read', 'mpython.light.read', 'mpython.touchpad_p.read']) {
      assert.equal((await get('get_api', { query })).id, query)
    }
    assert.equal((await get('get_api', { query:'lcd_touch.Touch.read' })).available, false)
    if (v3.inventory) {
      assert.equal((await get('plan_display', { scene:'widgets' })).example, 'v3_lvgl_buttons')
      assert.equal((await get('get_example', { query:'v3_voice_colors' })).requires.files.length, 2)
    }
  }
  const z20 = pack.boards.find(b => b.id === 'LABPLUS_Z20')
  if (z20) {
    const z = { board: z20.id, firmwareVersion }
    const get = async (name, args) => (await call(c, name, { ...z, ...args })).result
    assert.equal((await get('resolve_pin', { pin:'P0' })).gpio, 1)
    assert.equal((await get('resolve_pin', { pin:'P5' })).gpio, 0)
    for (const lang of ['zh_CN', 'en']) {
      const guide = await get('get_programming_guide', { lang })
      assert.ok(guide.sections.some(s => s.text.includes('USB-OTG') && s.text.includes('DTR/RTS')))
      const recovery = await get('get_programming_guide', { lang, topics:['troubleshooting'] })
      assert.ok(recovery.sections.some(s => s.text.includes('GPIO0') && s.text.includes('RESET')))
    }
    for (const api of ['mpython.imu.read', 'mpython.button_b.is_pressed', 'mpython.magnetometer.read']) {
      assert.equal((await get('get_api', { query:api })).id, api)
    }
    for (const api of ['mpython.motor.set_speed', 'mpython.light.read', 'lcd_touch.Touch.read']) {
      assert.equal((await get('get_api', { query:api })).available, false)
    }
    for (const scene of ['camera', 'raw_touch']) assert.equal((await get('plan_display', { scene })).available, false)
    assert.equal((await get('plan_display', { scene:'drawing' })).example, 'z20_drawing')
    if (z20.modules.labplus_R1) {
      const guide = await get('get_programming_guide', { lang:'zh_CN' })
      assert.ok(guide.sections.some(s => s.example === 'labplus_r1_sensors' && s.text.includes('0x12')))
      for (const fn of ['drive', 'servo', 'ir_button', 'distance_cm', 'bottom', 'beep', 'stop']) {
        const query = 'labplus_R1.Robot.' + fn
        assert.equal((await get('get_api', { query })).id, query)
      }
      const sample = await get('get_example', { query:'labplus_r1_sensors' })
      assert.match(sample.code, /from labplus_R1 import Robot/)
    }
    if (z20.examples.some(e => e.id === 'z20_servo_center')) {
      const guide = await get('get_programming_guide', { lang:'zh_CN' })
      assert.ok(guide.sections.some(s => s.text.includes('from servo import Servo')))
      assert.ok(guide.sections.some(s => s.example === 'z20_servo_center' && s.text.includes('GPIO21')))
      const sample = await get('get_example', { query:'z20_servo_center' })
      assert.match(sample.code, /from servo import Servo/)
      assert.doesNotMatch(sample.code, /PWM\(/)
    }
    if (z20.modules.microbit_shield) {
      const shield = await get('get_external_module', { id: 'microbit-shield' })
      assert.equal(shield.address, 0x11)
      for (const n of [1, 2]) assert.equal((await get('get_api', {query:'microbit_shield.M' + n})).value, n)
      assert.deepEqual(shield.candidatePorts, ['I2C0'])
      assert.equal(shield.api, 'microbit_shield.motor.set_speed')
      assert.equal((await get('get_api', { query:shield.api })).parameters.speed.minimum, -100)
      assert.equal((await get('get_example', { query:'microbit_shield_motors' })).id, 'microbit_shield_motors')
      assert.ok(!z20.capabilities.includes('motor.dc'))
    }
    if (z20.inventory) {
      assert.equal((await get('plan_display', { scene:'widgets' })).example, 'z20_lvgl_buttons')
      assert.equal((await get('get_example', { query:'z20_voice_colors' })).requires.files.length, 2)
      assert.ok(z20.capabilities.includes('network.mqtt.client'))
    }
    await call(c, 'get_board', { ...z, target:'esp32s31' }, true)
  }
  if (pack.boards.some(b => b.id === board)) {
  const listed = (await call(c, 'list_boards', {firmwareVersion})).find(row => row.board === board)
  const product = await ask('get_board', {})
  for (const item of [listed, product]) {
    assert.equal(item.name, '乐动掌控Max')
    assert.equal(item.nameEn, 'Ledong Max')
  }
  for (const query of [listed.name, listed.nameEn]) {
    assert.equal((await ask('search_docs', {query}))[0].id, board)
  }
  const firmware=pack.boards.find(b=>b.id===board && b.profile==='standard').inventory
  const built=!!firmware
  const lv=firmware?.modules.lvgl?.symbols
  const port=firmware?.modules.lvgl_port?.symbols
  const widgets=lv?.label && lv.screen_active && port?.init && port.deinit
  assert.equal((await ask('check_capability', { id:'display.lvgl' })).status,
    built ? (widgets ? 'enabled' : 'disabled') : 'unknown')
  assert.equal((await ask('check_capability', { id:'network.mqtt.client' })).status, built?'enabled':'declared')
  const examples = await ask('list_examples', {})
  const selected = pack.boards.find(b => b.id === board && b.profile === 'standard')
  if (firmware) {
    const checked = await ask('list_examples', {appSha256:firmware.appSha256.toUpperCase()})
    assert.deepEqual(checked, examples)
  }
  const ids = new Set(examples.map(e => e.id))
  const initial = await call(c, 'get_programming_guide', select)
  assert.equal(initial.snapshot.snapshotVersion, pack.snapshotVersion)
  assert.equal(initial.result.basis, selected.capabilityBasis)
  assert.equal(initial.result.live, false)
  assert.equal(initial.result.available, true)
  assert.ok(initial.result.sections.every(s => s.topic === 'general' && s.text && !s.en))
  const topics = initial.result.availableTopics
  assert.ok(topics.includes('display') && topics.includes('pins'))
  assert.equal(topics.includes('audit'), built)
  assert.equal(topics.includes('models'), selected.guides.some(g => g.id === 'model-selection'))
  const unavailable = await ask('get_programming_guide', {topics:['absent']})
  assert.equal(unavailable.available, false)
  assert.deepEqual(unavailable.sections, [])
  for (const lang of ['zh_CN', 'en']) {
    const result = await ask('get_programming_guide', {lang, topics:[...topics, 'absent'], snapshotVersion:pack.snapshotVersion})
    assert.deepEqual(result.unavailableTopics, ['absent'])
    assert.deepEqual(result.sections.map(s => s.text), selected.programmingGuide.map(s => s[lang]))
    for (const s of result.sections) {
      if (s.example) assert.ok(ids.has(s.example), s.example)
      if (s.concept) assert.ok(selected.guides.some(g => g.lang === lang && g.id === s.concept), s.concept)
    }
    for (const id of ['face_identity', 'face_identity_lcd', 'lvgl_camera', 'lvgl_preview']) {
      assert.equal(result.sections.some(s => s.example === id), ids.has(id), id)
    }
  }
  assert.deepEqual([...ids], selected.examples.map(e => e.id))
  for (const item of examples) {
    assert.deepEqual(await ask('get_dependencies', {query:item.id}), item.requires, item.id)
    assert.equal((await ask('get_example', {query:item.downloadPath})).id, item.id)
  }
  for (const guide of selected.guides) {
    for (const [, id] of guide.body.matchAll(/\]\(example:([\w-]+)\)/g)) assert.ok(ids.has(id), id)
    for (const id of guide.embeddedExamples || []) assert.ok(ids.has(id), id)
  }
  for (const id of ['ble_advertise', 'espnow_receive', 'mqtt_loopback', 'face_identity', 'live_qr']) {
    const example = await ask('get_example', {query:id})
    const deps = await ask('get_dependencies', {query:id})
    assert.equal(example.id === id, ids.has(id))
    assert.equal(deps.available !== false, ids.has(id))
    assert.equal((await ask('search_docs', {query:id})).some(r => r.id === id), ids.has(id))
  }
  for (const lang of ['zh_CN', 'en']) {
    const official = await ask('get_concept', {topic:'esp-vision-resources', lang})
    assert.match(official.body, /docs\.espressif\.com\/projects\/esp-vision\//)
    const guide = await ask('get_concept', {topic:'model-selection', lang})
    const reference = await ask('get_concept', {topic:'official-models', lang})
    if (!ids.has('hand_photo') && !ids.has('tf_sine')) {
      assert.equal(guide.available, false)
      assert.equal(reference.available, false)
      continue
    }
    assert.match(reference.body, /examples\/human_face_recognition/)
    assert.match(reference.body, /examples\/micro_speech/)
    assert.equal(guide.body.includes('example:espdet_face'), ids.has('espdet_face'))
    if (ids.has('tf_person')) assert.match(guide.body, /person_detect\.tflite/)
    if (ids.has('face_identity')) assert.match(guide.body, /human_face_recognition/)
  }
  const recognition = await ask('search_docs', {query:'人脸识别'})
  assert.equal(recognition.some(item => item.id === 'model-selection'), ids.has('face_identity'))
  const face = firmware?.modules.espdl?.symbols
  const identify = ['enroll','recognize','ids','delete','deinit'].every(k => !!face?.['FaceRecognizer.' + k])
  assert.equal((await ask('check_capability', { id:'ai.face_recognition' })).status,
    built ? (identify ? 'enabled' : 'disabled') : 'unknown')
  assert.equal(examples.some(e => e.id === 'face_identity'), identify)
  for (const [id, query] of [['tf_sine','预测正弦值'], ['tf_person','判断有没有人'],
    ['hand_photo','找手掌'], ['single_object','识别单件物品']]) {
    const found = (await ask('search_docs', {query})).some(e => e.id === id)
    const enabled = examples.some(e => e.id === id)
    assert.equal(found, enabled)
    const example = await ask('get_example', {query:id})
    if (!enabled) {
      assert.equal(example.available, false)
      continue
    }
    const deps = await ask('get_dependencies', {query:id})
    assert.ok(deps.files.length)
    for (const path of deps.files) assert.ok(example.code.includes(path))
    assert.equal(deps.capabilities.includes('camera'), ['tf_person','single_object'].includes(id))
  }
  const math=await ask('get_capability',{id:'python.math'})
  assert.equal(math.status,built?'enabled':'unknown')
  assert.equal(math.basis,built?'build':'source')
  assert.equal(math.live,false)
  assert.equal((await ask('check_capability', { id:'network.mqtt.broker' })).status, 'unsupported')
  assert.equal((await ask('find_modules_by_capability', { id:'sensing.distance' })).length, 2)
  assert.equal((await ask('check_module_compatibility', { id:'hcsr04', port:'GPIO42/43' })).status, 'conditional')
  assert.equal((await ask('check_module_compatibility', { id:'hcsr04', port:'I2C0-A' })).status, 'conflict')
  assert.equal((await ask('resolve_pin',{pin:42})).gpio,42)
  assert.equal((await ask('resolve_pin',{pin:0})).available,false)
  assert.equal((await ask('check_pin_capability',{pin:61,mode:'digital_out'})).supported,false)
  assert.equal((await ask('check_pin_capability',{pin:42,mode:'adc'})).supported,true)
  assert.deepEqual((await ask('check_pin_conflicts',{pins:[42,42,61,99]})).conflicts.map(c=>c.reason),
    ['DUPLICATE','RESERVED','UNKNOWN_PIN'])
  assert.equal((await ask('list_external_modules',{})).filter(m=>m.driverScope==='generic').length,27)
  assert.equal((await ask('check_module_compatibility',{id:'relay',port:'GPIO42/43',mode:'pwm'})).status,'conflict')
  assert.deepEqual((await ask('find_available_ports',{id:'led',mode:'pwm'})).candidatePorts,['GPIO42/43','GPIO44/45','GPIO46/47'])
  assert.equal((await ask('get_api',{query:'mpython.PIN_MAP'})).value.P0,42)
  assert.equal((await ask('get_api',{query:'water_level.WaterLevelSensor'})).integerPin,'gpio')
  assert.equal((await ask('get_api',{query:'gas.GasSensor'})).integerPin,'gpio')
  for (const pin of ['P0','p0','IO42','gpio42','42',42]) assert.equal((await ask('resolve_pin',{pin})).gpio,42)
  for (const pin of [0,'0','P7','P42']) assert.equal((await ask('resolve_pin',{pin})).available,false)
  assert.deepEqual((await ask('check_pin_conflicts',{pins:['P0','IO42','P5','P19','P20','P7']})).conflicts.map(c=>c.reason),
    ['DUPLICATE','RESERVED','RESERVED','RESERVED','UNKNOWN_PIN'])
  assert.equal((await ask('check_pin_capability',{pin:'P6',mode:'adc'})).supported,true)
  assert.equal((await ask('find_available_ports',{id:'led',occupiedPins:['P1']})).candidatePorts.includes('GPIO42/43'),false)
  assert.equal((await ask('get_external_module',{id:'led'})).driver,'machine')
  assert.equal((await ask('get_external_module',{id:'water_level'})).source,'machine')
  if (pack.boards.find(b=>b.id===board).externalModules.some(m=>m.id==='digital_tracker')) {
    assert.equal((await ask('get_external_module',{id:'循迹传感器(数字)'})).options[0].modes.length,2)
    assert.equal((await ask('get_external_module',{id:'RGB灯带成品(7灯)'})).product.pixels,7)
    assert.equal((await ask("get_external_module",{id:"RGB LED(4灯)"})).product.pixels,4)
    assert.deepEqual((await ask('find_available_ports',{id:'电流传感器'})).askUserFor,['address'])
    assert.ok((await ask('find_available_ports',{id:'电流传感器',address:109})).candidatePorts.length)
  }
  assert.equal((await ask('get_api',{query:'mpython.MPythonPin'})).available,false)
  assert.equal((await ask('get_api',{query:'hcsr04.HCSR04'})).integerPin,'gpio')
  const inventory=await ask('list_firmware_modules',{})
  if (pack.boards.find(b=>b.id===board && b.profile==='standard').inventory) {
    assert.match(inventory.appSha256,/^[a-f0-9]{64}$/)
    assert.ok(inventory.modules.some(m=>m.module==='builtins'))
    const item=await ask('get_firmware_api',{module:'machine',symbol:'Pin.value'})
    assert.equal(item.symbols['Pin.value'].evidence,'native')
    assert.equal(item.apiSource,'micropython')
    assert.equal(item.topic,'io')
    assert.ok(Object.values(item.references).some(url=>url.includes('/v1.28.0/')))
    assert.ok(Object.values(item.references).every(url=>!url.includes('{target}')))
    assert.equal((await ask('get_firmware_api',{module:'math',symbol:'missing'})).available,false)
  } else assert.equal(inventory.available,false)
  const occupied = [{ id:'sht20', port:'I2C0-A' }]
  const pairs = ['GPIO42/43','GPIO44/45','GPIO46/47']
  const primary = await ask('find_available_ports', {id:'sht20'})
  assert.equal(primary.recommendedPort, 'I2C0-A')
  assert.equal(primary.i2cRoutes[0].setup, 'mpython.i2c()')
  const second = await ask('find_available_ports', {id:'sht20', occupied})
  assert.deepEqual(second.candidatePorts, pairs)
  assert.equal(second.i2cRoutes[0].setup, 'machine.I2C(1, scl=machine.Pin(42), sda=machine.Pin(43), freq=100000)')
  assert.equal(second.electricalVerified, false)
  const shared = await ask('find_available_ports', {id:'bluebit-ultrasonic', occupied})
  assert.deepEqual(shared.candidatePorts, ['I2C0-B','I2C0-C',...pairs])
  assert.equal(shared.i2cRoutes[0].reuse, true)
  assert.equal(shared.i2cRoutes[0].setup, null)
  const spare = {id:'sht20',port:pairs[0]}
  const led = {id:'led',port:pairs[0],mode:'pwm'}
  const issues = async placements => (await ask('check_resource_conflicts',{placements})).conflicts.map(c=>c.reason)
  const reader = await ask('find_available_ports',{id:'mfrc522'})
  assert.deepEqual(reader.candidatePorts,pairs)
  assert.equal(reader.i2cRoutes[0].softI2c,false)
  assert.deepEqual((await ask('find_available_ports',{id:'mfrc522',softI2c:true})).candidatePorts,[])
  assert.deepEqual(await issues([{id:'mfrc522',port:pairs[0],softI2c:true}]),['SOFT_I2C_UNAVAILABLE'])
  assert.deepEqual(await issues([...occupied,spare]), [])
  assert.deepEqual(await issues([...occupied,{id:'sht20',port:'I2C0-B'}]), ['I2C_ADDRESS_IN_USE'])
  assert.deepEqual(await issues([spare,{id:'bluebit-ultrasonic',port:pairs[1]}]), ['I2C_BUS_PIN_CONFLICT'])
  assert.deepEqual(await issues([spare,led]), ['PORT_OR_PIN_IN_USE'])
  assert.deepEqual(await issues([led,spare]), ['PORT_OR_PIN_IN_USE'])
  assert.equal((await ask('find_available_ports',{id:'sht20',occupied:[...occupied,led],occupiedPins:[45]})).recommendedPort, pairs[2])
  const two = [...occupied,spare]
  assert.equal((await ask('find_available_ports',{id:'sht20',occupied:two,softI2c:false})).recommendedPort, null)
  const third = await ask('find_available_ports',{id:'sht20',occupied:two})
  assert.equal(third.recommendedPort, pairs[1])
  assert.equal(third.i2cRoutes[0].softI2c,true)
  assert.equal(third.i2cRoutes[0].setup,'machine.SoftI2C(scl=machine.Pin(44), sda=machine.Pin(45), freq=100000)')
  const soft = {id:'sht20',port:pairs[1],softI2c:true}
  assert.deepEqual(await issues([...two,soft,{...soft,port:pairs[2]}]),[])
  assert.deepEqual(await issues([{...soft,port:'I2C0-A'}]),['SOFT_I2C_UNAVAILABLE'])
  assert.equal((await ask('find_available_ports',{id:'sht20',occupied:[...two,soft],occupiedPins:[47]})).recommendedPort,null)
  assert.deepEqual((await ask('find_available_ports',{id:'sht20',softI2c:true})).candidatePorts,pairs)
  assert.equal((await ask('check_pin_capability',{pin:45,mode:'soft_i2c'})).supported,true)
  assert.equal((await ask('check_module_compatibility',{...spare,occupiedPins:[43]})).status,'conflict')
  assert.equal((await ask('check_pin_capability',{pin:43,mode:'i2c'})).supported,true)
  assert.equal((await ask('check_pin_capability',{pin:24,mode:'i2c'})).supported,false)
  assert.equal((await ask('get_api',{query:'bluebit.GasSensor.detect'})).id,'bluebit.GasSensor.detect')
  const photo = (await call(c, 'get_board', select)).result.photos[0]
  assert.ok(photo.file.endsWith('Ledong-MAX-product.png'))
  const plan = (scene, active, uses) => ask('plan_display', {scene, active, uses})
  const drawing = await plan('drawing', 'none')
  assert.equal(drawing.owner, 'display')
  assert.equal(drawing.action, 'open')
  assert.equal(drawing.ownerQuery, firmware?.modules.display?.symbols.owner ? 'display.owner()' : null)
  assert.equal(drawing.live, false)
  assert.deepEqual(drawing.cleanup, ['lcd.deinit()'])
  assert.equal((await plan('photo', 'none')).example, 'image_load')
  assert.equal((await plan('qr', 'display')).example, 'qr')
  assert.equal((await plan('camera', 'none')).example, 'camera')
  assert.equal((await plan('camera', 'none')).releaseCameraIfCreated, true)
  assert.deepEqual((await plan('raw_touch', 'none')).cleanup, ['tp.deinit()', 'lcd.deinit()'])
  assert.equal((await plan('drawing')).action, 'inspect')
  assert.deepEqual((await plan('drawing', 'display')).cleanup, [])
  assert.deepEqual((await plan('drawing', 'display', ['display','lvgl'])).conflicts, ['lvgl'])
  const offscreen = await plan('offscreen', 'lvgl', ['display'])
  assert.equal(offscreen.action, 'leave_unchanged')
  assert.equal(offscreen.owner, null)
  assert.deepEqual(offscreen.conflicts, ['display'])
  const ui = await plan('widgets', 'display', ['lvgl', 'display', 'raw_touch'])
  if (widgets && lv.button && lv['obj.add_event_cb'] && lv['EVENT.CLICKED']) {
    assert.equal(ui.action, 'switch')
    assert.equal(ui.owner, 'lvgl')
    if (port.flush && lv['ALIGN.CENTER']) {
      assert.deepEqual(ui.uiDebug, {capture:'screen', preview:'lvgl_port.flush()', example:'lvgl_preview'})
      assert.equal((await ask('get_api', {query:'lvgl_port.flush'})).id, 'lvgl_port.flush')
    } else assert.equal(ui.uiDebug, undefined)
    assert.equal(drawing.uiDebug, undefined)
    assert.deepEqual(ui.conflicts, ['display','raw_touch'])
    assert.deepEqual(ui.cleanup, ['lvgl_port.deinit()'])
    assert.equal((await plan('raw_touch', 'lvgl')).action, 'switch')
    if (lv['canvas.set_buffer'] && lv['obj.invalidate'] && firmware.modules.sensor) {
      const embedded = await plan('camera_widgets', 'none')
      assert.equal(embedded.example, 'lvgl_camera')
      assert.equal(embedded.owner, 'lvgl')
      assert.match(embedded.refresh, /invalidate/)
      const reuse = await plan('camera', 'lvgl')
      assert.equal(reuse.action, 'reuse')
      assert.deepEqual(reuse.cleanup, [])
      assert.equal((await plan('drawing', 'lvgl')).owner, 'lvgl')
    }
  } else {
    assert.equal(ui.available, false)
  }
  const guidance = (await ask('get_board', {})).displayGuidance
  assert.equal(guidance.live, false)
  assert.equal(guidance.states['display.lvgl'], built ? (widgets ? 'enabled' : 'disabled') : 'unknown')
  assert.equal(guidance.guidance, (await ask('get_concept', {topic:'display-selection'})).body)
  assert.match(guidance.guidance, /lv\.canvas/)
  assert.match(guidance.guidance, /lcd\.deinit\(\)/)
  assert.match((await ask('get_concept', {topic:'display-selection', lang:'en'})).body, /lvgl_port\.deinit/)
  assert.match((await ask('get_api', {query:'display.Display.write'})).doc, /LVGL/)
  if (built && widgets) {
    assert.deepEqual((await ask('get_firmware_api', {module:'lvgl_port', symbol:'init'})).displayGuidance, guidance)
  }
  for (const [id, supported] of [['lvgl_controls', widgets && lv.button && lv['obj.add_event_cb'] && lv['EVENT.CLICKED']],
                                  ['lvgl_preview', widgets && port.flush && lv['ALIGN.CENTER']],
                                  ['lvgl_camera', widgets && lv.canvas && lv['canvas.set_buffer'] && lv['obj.invalidate'] && firmware?.modules.sensor]]) {
    const example = await ask('get_example', {query:id})
    assert.equal(guidance.examples.includes(id), !!supported)
    if (!supported) {
      assert.equal(example.available, false)
      continue
    }
    assert.match(example.code, /lvgl_port\.deinit\(\)/)
    if (id === 'lvgl_preview') assert.match(example.code, /lvgl_port\.flush\(\)/)
    assert.doesNotMatch(example.code, /display\.Display|lcd\.write|lcd_touch\.Touch|educore\.oled/)
  }
  const wiring = (await call(c, 'get_wiring', select)).result
  assert.match(wiring.interfaces['GPIO42/43'], /GPIO42、GPIO43/)
  assert.ok(wiring.diagrams.some(r => r.url.endsWith('Ledong-MAX-v1.png')))
  assert.ok((await call(c, 'search_docs', { ...select, query: '产品外观' })).result.some(r => r.file === photo.file))
  const q = { ...select, query: 'mpython.motor.set_speed' }
  assert.equal((await call(c, 'get_api', q)).result.parameters.speed.minimum, -100)
  assert.equal((await call(c, 'get_example', { ...select, query: 'light' })).result.id, 'light')
  assert.equal((await call(c, 'get_concept', { ...select, topic: 'target-support/labplus' })).result.lang, 'zh_CN')
  assert.ok((await call(c, 'search_docs', { ...select, query: '马达' })).result.some(s => s.id === q.query))
  for (const bad of [{ board: 'unknown' }, { target: 'esp32s3' }, { profile: 'absent' },
    { appSha256: '0'.repeat(64) }, { firmwareVersion: firmwareVersion + '-dirty' }, { snapshotVersion: 'wrong' }]) {
    await call(c, 'get_api', { ...q, ...bad }, true)
    assert.equal((await call(c, 'get_programming_guide', { ...select, ...bad }, true)).code, 'BOARD_OR_VERSION_MISMATCH')
  }
  }
} finally { await c.close() }

if (pack.boards.some(b => b.id === board)) {
// Negative fixture: a second board on the very same MCU must not inherit any Ledong Max API.
const other = { id: 'FIXTURE', target: 'esp32s31', profile: 'standard', modules: {}, examples: [] }
const remapped = { ...other, id:'REMAPPED', pinMap:{P0:18,P1:0}, pins:[{gpio:18,port:'GPIO18'},{gpio:0,port:'GPIO0'}],
  ports:{ EXT:{pins:['GPIO3','GPIO18'],bus:'I2C0',i2c:{configurable:true,controller:0,scl:18,sda:3}} },
  externalModules:[{id:'sht20',interface:'i2c',address:64,candidatePorts:['EXT'],status:'conditional'}] }
const server = createLabplus([{ ...pack, boards: [...pack.boards, other, remapped] }])
const [left, right] = InMemoryTransport.createLinkedPair()
const local = client()
try {
  await Promise.all([server.connect(left), local.connect(right)])
  for (const [name, query] of [['get_api', 'mpython.motor.set_speed'], ['get_example', 'light']]) {
    const r = await call(local, name, { board: other.id, firmwareVersion, query })
    assert.equal(r.result.available, false)
  }
  assert.equal((await call(local, 'get_board', {board:other.id, firmwareVersion})).result.displayGuidance, undefined)
  assert.equal((await call(local, 'get_programming_guide', {board:other.id, firmwareVersion})).result.available, false)
  assert.equal((await call(local,'find_available_ports',{board:other.id,firmwareVersion,id:'sht20'})).result.available,false)
  for (const [pin,gpio] of [['P0',18],[0,0],['IO0',0],['P1',0]]) {
    assert.equal((await call(local,'resolve_pin',{board:remapped.id,firmwareVersion,pin})).result.gpio,gpio)
  }
  assert.equal((await call(local,'resolve_pin',{board:other.id,firmwareVersion,pin:'P0'})).result.available,false)
  const mapped = (await call(local,'find_available_ports',{board:remapped.id,firmwareVersion,id:'sht20'})).result
  assert.equal(mapped.i2cRoutes[0].setup,'machine.I2C(0, scl=machine.Pin(18), sda=machine.Pin(3), freq=100000)')
  assert.deepEqual((await call(local,'find_available_ports',{board:remapped.id,firmwareVersion,id:'sht20',softI2c:true})).result.candidatePorts,[])
  assert.equal((await call(local, 'plan_display', {board:other.id, firmwareVersion, scene:'drawing'})).result.available, false)
  assert.throws(() => createLabplus([pack, pack]), /Duplicate/)
} finally { await local.close(); await server.close() }

// The same tool and exact-version selection must work through a remote client.
}
const alternate = { ...pack, firmwareVersion: firmwareVersion + '-fixture', snapshotVersion: 'alternate',
  boards: [{ ...pack.boards[0], programmingGuide: [{topic:'general', en:'Alternate', zh_CN:'另一版本'}] }] }
const http = labplusHttp([pack, alternate]).listen(0, '127.0.0.1')
const remote = client()
try {
  await once(http, 'listening')
  const url = new URL(`http://127.0.0.1:${http.address().port}/mcp`)
  assert.equal((await fetch(url, {method:'POST', headers:{Origin:'https://example.invalid'}})).status, 403)
  assert.equal((await fetch(url)).status, 405)
  await remote.connect(new StreamableHTTPClientTransport(url))
  if (pack.boards[0].capabilities.includes('display.lpui')) {
    const lookup = await call(remote, 'search_knowledge', {...select, query:'lpui.Screen.update', kind:'api', limit:1})
    assert.equal(lookup.result[0].id, 'lpui.Screen.update')
    await call(remote, 'search_knowledge', {...select, query:'lpui', snapshotVersion:'wrong'}, true)
  }
  const first = await call(remote, 'get_programming_guide', select)
  assert.equal(first.snapshot.snapshotVersion, pack.snapshotVersion)
  const alt = {board:alternate.boards[0].id, firmwareVersion:alternate.firmwareVersion, lang:'en'}
  await call(remote, 'get_programming_guide', {...alt, snapshotVersion:pack.snapshotVersion}, true)
  const current = await call(remote, 'get_programming_guide', alt)
  assert.deepEqual(current.result.sections, [{topic:'general', text:'Alternate'}])
} finally {
  await remote.close()
  http.close()
  http.closeAllConnections()
}
console.log('Labplus MCP checks passed')
