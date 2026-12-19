// SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
// SPDX-License-Identifier: Apache-2.0
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import assert from 'node:assert/strict'
import { Client } from '@modelcontextprotocol/sdk/client/index.js'
import { StdioClientTransport } from '@modelcontextprotocol/sdk/client/stdio.js'
import { InMemoryTransport } from '@modelcontextprotocol/sdk/inMemory.js'
import { createLabplus } from './labplus.mjs'

const path = process.argv[2]
const pack = JSON.parse(readFileSync(path, 'utf8'))
const firmwareVersion = pack.firmwareVersion
const board = 'LABPLUS_LEDONG_MAX_S31'
const select = { firmwareVersion, board }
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
  const firmware=pack.boards.find(b=>b.id===board && b.profile==='standard').inventory
  const built=!!firmware
  const lv=firmware?.modules.lvgl?.symbols
  const port=firmware?.modules.lvgl_port?.symbols
  const widgets=lv?.label && lv.screen_active && port?.init && port.deinit
  assert.equal((await ask('check_capability', { id:'display.lvgl' })).status,
    built ? (widgets ? 'enabled' : 'disabled') : 'unknown')
  assert.equal((await ask('check_capability', { id:'network.mqtt.client' })).status, built?'enabled':'declared')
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
  assert.equal((await ask('list_external_modules',{})).filter(m=>m.driverScope==='generic').length,20)
  assert.equal((await ask('check_module_compatibility',{id:'relay',port:'GPIO42/43',mode:'pwm'})).status,'conflict')
  assert.deepEqual((await ask('find_available_ports',{id:'led',mode:'pwm'})).candidatePorts,['GPIO42/43','GPIO44/45','GPIO46/47'])
  assert.equal((await ask('get_api',{query:'mpython.MPythonPin'})).integerPin,'gpio')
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
  assert.deepEqual((await ask('find_available_ports', {id:'sht20', occupied})).candidatePorts, [])
  assert.deepEqual((await ask('find_available_ports', {id:'bluebit-ultrasonic', occupied})).candidatePorts, ['I2C0-B','I2C0-C'])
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
    { firmwareVersion: firmwareVersion + '-dirty' }, { snapshotVersion: 'wrong' }]) {
    await call(c, 'get_api', { ...q, ...bad }, true)
  }
} finally { await c.close() }

// Negative fixture: a second board on the very same MCU must not inherit any Ledong API.
const other = { id: 'FIXTURE', target: 'esp32s31', profile: 'standard', modules: {}, examples: [] }
const server = createLabplus([{ ...pack, boards: [...pack.boards, other] }])
const [left, right] = InMemoryTransport.createLinkedPair()
const local = client()
try {
  await Promise.all([server.connect(left), local.connect(right)])
  for (const [name, query] of [['get_api', 'mpython.motor.set_speed'], ['get_example', 'light']]) {
    const r = await call(local, name, { board: other.id, firmwareVersion, query })
    assert.equal(r.result.available, false)
  }
  assert.equal((await call(local, 'get_board', {board:other.id, firmwareVersion})).result.displayGuidance, undefined)
  assert.equal((await call(local, 'plan_display', {board:other.id, firmwareVersion, scene:'drawing'})).result.available, false)
  assert.throws(() => createLabplus([pack, pack]), /Duplicate/)
} finally { await local.close(); await server.close() }
console.log('Labplus MCP checks passed')
