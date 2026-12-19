// SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
// SPDX-License-Identifier: Apache-2.0
// A separate local endpoint. No change to the public ESP-VISION catalog or tool schemas.
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js'
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js'
import { z } from 'zod'

// Only boards with a versioned selection guide opt into this advice.
function displayGuidance(board) {
  const guide = board.guides?.find(g => g.id === 'display-selection' && g.lang === 'zh_CN')
  if (!guide) return {}
  return { displayGuidance: {
    topic: guide.id, guidance: guide.body,
    examples: board.examples.filter(e => e.modules.some(m => ['display', 'lvgl_port'].includes(m))).map(e => e.id),
    states: Object.fromEntries((board.features || []).filter(f => f.id.startsWith('display.')).map(f => [f.id, f.status])),
    live: false,
  } }
}

// The agent maps the user's goal to a scene. The catalog supplies build evidence,
// never live ownership. Reusing an owner must not create or free another handle.
function planDisplay(board, { scene, active, uses }) {
  if (!board.guides?.some(g => g.id === 'display-selection')) return null
  const has = id => board.capabilities.includes(id)
  const examples = new Set(board.examples.map(e => e.id))
  const camera = scene === 'camera' || scene === 'camera_widgets'
  const widgets = scene === 'widgets' || scene === 'camera_widgets'
  const plan = {
    scene, active, live: false, topic: 'display-selection',
    basis: board.inventory ? 'build' : 'source',
    ownerQuery: board.inventory?.modules.display?.symbols.owner ? 'display.owner()' : null,
  }
  const unavailable = reason => ({ ...plan, available: false, reason })
  if (scene === 'offscreen') {
    return { ...plan, available: true, owner: null, action: 'leave_unchanged', conflicts: uses }
  }
  if (!has('display.lcd')) return unavailable('display.lcd')
  if (camera && !has('camera')) return unavailable('camera')
  if (scene === 'qr' && !has('graphics.qrcode')) return unavailable('graphics.qrcode')
  if (scene === 'photo' && !board.modules.image?.some(s => s.name === 'load')) return unavailable('image.load')
  if (scene === 'raw_touch' && !has('display.touch')) return unavailable('display.touch')

  const owner = widgets || (active === 'lvgl' && scene !== 'raw_touch') ? 'lvgl' : 'display'
  const lv = owner === 'lvgl'
  const example = lv ? (camera ? 'lvgl_camera' : widgets ? 'lvgl_controls' : null)
    : ({ raw_touch: 'touch', photo: 'image_load' }[scene] || scene)
  if (lv && !has('display.lvgl')) return unavailable('display.lvgl')
  if (example && !examples.has(example)) return unavailable(example)
  if (lv && !widgets && !camera) {
    const symbols = board.inventory?.modules.lvgl?.symbols
    if (!symbols?.canvas || !symbols['canvas.set_buffer'] || !symbols['obj.invalidate'] || !symbols['COLOR_FORMAT.RGB565']) {
      return unavailable('lv.canvas')
    }
  }
  const action = active === 'unknown' ? 'inspect' : active === owner ? 'reuse' : active === 'none' ? 'open' : 'switch'
  return {
    ...plan, available: true, owner, action, example,
    ...(lv && board.inventory?.modules.lvgl_port?.symbols.flush && examples.has('lvgl_preview')
      ? { uiDebug: { capture: 'screen', preview: 'lvgl_port.flush()', example: 'lvgl_preview' } } : {}),
    conflicts: uses.filter(resource => lv ? resource !== 'lvgl' : resource === 'lvgl'),
    before: {
      inspect: 'Inspect existing code and handles before initialization. Do not probe by opening a driver.',
      reuse: 'Use existing handles. Leave teardown to their creator.',
      open: 'Initialize once. Check for a separate touch handle before LVGL initialization.',
      switch: lv ? 'Release owned touch and LCD handles first. Stop if either belongs to another component.'
        : 'Release lvgl_port outside callbacks before opening a direct display or raw touch handle.',
    }[action],
    releaseCameraIfCreated: camera,
    refresh: lv ? (widgets && !camera ? 'Update widget properties' : 'Use a persistent RGB565 lv.canvas and invalidate it')
      : 'lcd.write(img)',
    cleanup: ['reuse', 'inspect'].includes(action) ? [] : lv ? ['lvgl_port.deinit()']
      : scene === 'raw_touch' ? ['tp.deinit()', 'lcd.deinit()'] : ['lcd.deinit()'],
  }
}

const summary = ({ id, target, profile, name, chip, capabilities, disabled, capabilityBasis, inventory, features = [] }) =>
  ({ id, target, profile, name, chip, capabilities, disabled, capabilityBasis, appSha256:inventory?.appSha256, live:false,
    states: Object.fromEntries(features.map(f => [f.id, f.status])) })
const signature = ({ id, signatures }) => ({ id, signatures })
const match = (value, query) => JSON.stringify(value).toLowerCase().includes(query.toLowerCase())

export function createLabplus(packs) {
  if (!packs.length) throw new Error('Provide one or more generated labplus.json paths')
  const records = new Map()
  for (const pack of packs) {
    if (pack.schemaVersion !== 1 || !pack.firmwareVersion || !pack.snapshotVersion || !pack.boards.length) {
      throw new Error('Invalid Labplus catalog')
    }
    for (const b of pack.boards) {
      const key = JSON.stringify([pack.firmwareVersion, b.id, b.profile])
      if (records.has(key)) throw new Error('Duplicate firmware, board and profile: ' + key)
      records.set(key, { pack, b })
    }
  }
  const server = new McpServer({ name: 'labplus-knowledge', version: '1.0.0' })
  const json = (value, isError = false) => ({ isError, content: [{ type: 'text', text: JSON.stringify(value) }] })
  const inventory = () => Array.from(records.values(), ({ b, pack }) => ({
    firmwareVersion: pack.firmwareVersion, snapshotVersion: pack.snapshotVersion,
    board: b.id, target: b.target, profile: b.profile, name: b.name, basis:b.capabilityBasis, appSha256:b.inventory?.appSha256,
  }))
  server.tool('list_firmware_versions', 'Exact local versions and board profiles.', {}, async () =>
    json({ firmwareVersions: [...new Set(packs.map(p => p.firmwareVersion))], snapshots: inventory() }))
  server.tool('list_boards', 'List Labplus boards. Use these exact IDs and firmware versions.', {
    firmwareVersion: z.string().optional(),
  }, async ({ firmwareVersion }) => json(inventory().filter(row => !firmwareVersion || row.firmwareVersion === firmwareVersion)))
  const selection = {
    board: z.string(), firmwareVersion: z.string(), profile: z.string().default('standard'),
    snapshotVersion: z.string().optional(), target: z.string().optional(),
  }
  function tool(name, description, fields, fn) {
    server.tool(name, description, { ...selection, ...fields }, async args => {
      const entry = records.get(JSON.stringify([args.firmwareVersion, args.board, args.profile]))
      if (!entry || (args.target !== undefined && args.target !== entry.b.target) ||
          (args.snapshotVersion !== undefined && args.snapshotVersion !== entry.pack.snapshotVersion)) {
        return json({ code: 'BOARD_OR_VERSION_MISMATCH' }, true)
      }
      const { b, pack } = entry
      const snapshot = { board: b.id, target: b.target, profile: b.profile, firmwareVersion: pack.firmwareVersion,
        snapshotVersion: pack.snapshotVersion, sourceCommit: pack.sourceCommit }
      const result = fn(b, args, pack.wikiTopics)
      return json({ snapshot, result: result ?? { available: false, reason: 'Not documented for this board and profile' } })
    })
  }
  tool('get_board', 'Product, peripherals, storage and display selection. Check displayGuidance before generating LCD or LVGL code.', {}, b => ({
    ...summary(b), ...displayGuidance(b), product: b.product, photos: b.photos || [], summary: b.summary, resources: b.resources, start: b.start, partitions: b.partitions,
  }))
  tool('plan_display', 'Select one LCD owner before writing UI code. Infer the scene from the requested effect. Supply active from code or a verified observation, and uses for simultaneous resources in the proposed code. Static only.', {
    scene: z.enum(['offscreen', 'drawing', 'photo', 'qr', 'camera', 'raw_touch', 'widgets', 'camera_widgets']),
    active: z.enum(['none', 'display', 'lvgl', 'unknown']).default('unknown'),
    uses: z.array(z.enum(['display', 'raw_touch', 'lvgl'])).default([]),
  }, planDisplay)
  tool('get_capabilities', 'Configured and disabled features. Runtime presence is separate.', {}, b =>
    ({ ...summary(b), features: b.features || [], modules: Object.keys(b.modules) }))
  const features = b => b.features || []
  const accessories = b => b.externalModules || []
  const moduleId = { id: z.string().min(1) }
  const byId = (b, a) => accessories(b).find(m => m.id === a.id)
  const feature = (b, a) => features(b).find(f => f.id === a.id)
  tool('list_capabilities', 'Capabilities in this profile including external and unknown states.', {}, features)
  tool('get_capability', 'Look up a capability with its providers.', moduleId, feature)
  tool('check_capability', 'Enabled means build evidence, declared means source only. Neither verifies hardware. External needs an accessory.', moduleId,
    (b,a) => feature(b,a) || { id:a.id, status:'unknown' })
  tool('find_boards', 'Within this firmware version, find profiles with all requested onboard capabilities.',
    { requires:z.array(z.string()).min(1) }, (_b,a) => inventory().filter(row =>
      row.firmwareVersion === a.firmwareVersion && a.requires.every(key =>
        records.get(JSON.stringify([row.firmwareVersion,row.board,row.profile])).b.capabilities?.includes(key))))
  tool('list_external_modules', 'Accessories with a driver binding, not detected hardware.', {}, accessories)
  tool('get_external_module', 'External driver, API and candidate connectors.', moduleId, byId)
  tool('find_modules_by_capability', 'Accessories providing a capability ID.', moduleId,
    (b,a) => accessories(b).filter(m => m.provides.includes(a.id)))
  const mode = z.enum(['digital_in','digital_out','adc','pwm']).optional()
  const placement = z.object({ id:z.string(), port:z.string(), mode, address:z.number().int().min(0).max(127).optional() })
  const occupied = z.array(placement).default([])
  function conflicts(b, placements) {
    const issues = [], used = new Set(), addresses = new Set(b.occupiedAddresses || [])
    for (const entry of placements) {
      const m = byId(b,entry)
      if (!m?.candidatePorts.includes(entry.port) || (entry.mode &&
          !m.options?.some(o => o.modes.includes(entry.mode) && o.candidatePorts.includes(entry.port)))) {
        issues.push({ ...entry, reason:'UNKNOWN_MODULE_OR_PORT' })
        continue
      }
      const port = b.ports[entry.port]
      if (m.interface === 'i2c') {
        const address = entry.address ?? m.address
        const key = port.bus + ':' + address
        if (address == null || (entry.address != null && entry.address !== m.address)) {
          issues.push({ ...entry, reason:'UNVERIFIED_ADDRESS' })
        }
        if (addresses.has(key)) issues.push({ ...entry, reason:'I2C_ADDRESS_IN_USE' })
        addresses.add(key)
      }
      // A plug consumes a connector. Separate I2C connectors can share the same bus.
      for (const key of [entry.port, ...(m.interface === 'i2c' ? [] : port.pins)]) {
        if (used.has(key)) { issues.push({ ...entry, reason:'PORT_OR_PIN_IN_USE' }); break }
        used.add(key)
      }
    }
    return issues
  }
  tool('check_resource_conflicts', 'Static port, pin and bus conflicts only. No live detection or electrical approval.',
    { placements:z.array(placement).min(1) }, (b,a) => ({ conflicts:conflicts(b,a.placements), live:false }))
  tool('find_available_ports', 'Candidate connectors after declared reservations. Verify electrical limits separately.',
    { ...moduleId, mode, occupied }, (b,a) => {
      const m=byId(b,a)
      return m && { status:m.status, live:false, candidatePorts:m.candidatePorts.filter(port =>
        !conflicts(b,[...a.occupied,{id:m.id,port,mode:a.mode}]).length) }
    })
  tool('check_module_compatibility', 'Check a proposed plug and declared resource use. Never assumes connection.',
    { ...moduleId, port:z.string(), mode, occupied }, (b,a) => {
      const m=byId(b,a)
      const issues=conflicts(b,[...a.occupied,{id:a.id,port:a.port,mode:a.mode}])
      return { status:!m?'unknown':issues.length?'conflict':m.status, conflicts:issues,
        electricalVerified:m?.electricalVerified ?? false, live:false }
    })
  const pin = z.number().int()
  const lookup = (b,gpio) => (b.pins || []).find(v => v.gpio === gpio)
  tool('resolve_pin', 'Look up a native GPIO number and its reservations.', {pin}, (b,a) => lookup(b,a.pin))
  tool('check_pin_capability', 'Static general IO support under this profile.', {pin,mode:mode.unwrap()}, (b,a) => {
    const p=lookup(b,a.pin)
    const required = {adc:'pin.analog',pwm:'pin.pwm',digital_in:'pin.digital',digital_out:'pin.digital'}[a.mode]
    return { supported:!!(!p?.reserved && p?.capabilities?.includes(a.mode) && b.capabilities.includes(required)),
      pin:p, required, live:false }
  })
  tool('check_pin_conflicts', 'Check native GPIO numbers for duplicate or reserved pins.',
    {pins:z.array(pin).min(1)}, (b,a) => {
      const used=new Set(), conflicts=[]
      for (const ref of a.pins) {
        const p=lookup(b,ref)
        const reason=!p?'UNKNOWN_PIN':p.reserved?'RESERVED':used.has(p.gpio)?'DUPLICATE':null
        if (reason) conflicts.push({ref,reason})
        if (p) used.add(p.gpio)
      }
      return {conflicts,live:false}
    })
  tool('get_pinout', 'Connector to GPIO mapping, including reserved pins.', {}, b => b.pins)
  tool('get_peripherals', 'Onboard devices, buses and entry points.', {}, b => b.peripherals)
  tool('get_wiring', 'Connector restrictions and external wiring guidance.', {}, b => ({
    pins: b.pins, pinSemantics:b.pinSemantics, notes: b.wiring, interfaces: b.product?.interfaces || {}, ports: b.ports || {},
    diagrams: b.resources.filter(r => r.kind === 'pinout'),
  }))
  function apiReference(topics, name, target) {
    const group=topics?.modules?.find(g=>g.items.includes(name)) ??
      (name.startsWith('_lp_') ? topics?.modules?.find(g=>g.id==='internal') : undefined)
    if (!group?.source) return {}
    const source=topics.sources?.find(s=>s.id===group.source)
    const links={...source?.links,...group.links}
    return {apiSource:group.source, topic:group.id,
      references:Object.fromEntries(Object.entries(links).map(([k,url])=>[k,url.replace('{target}',encodeURIComponent(target))]))}
  }
  tool('list_firmware_modules', 'Static native and frozen module inventory for a specific app build.', {}, (b,_,topics) => {
    const inv=b.inventory
    if (!inv) return null
    return { appSha256:inv.appSha256, missingSources:inv.missingSources, live:false,
      modules:Object.entries(inv.modules).map(([module,m])=>({module, origins:m.origins,
        apiSource:apiReference(topics,module,b.target).apiSource,
        count:Object.keys(m.symbols).length, unresolvedImports:m.unresolvedImports})) }
  })
  tool('get_firmware_api', 'Static module members or exact symbol. Check evidence and imports before use.',
    {module:z.string(), symbol:z.string().optional()}, (b,a,topics) => {
      if (!Object.hasOwn(b.inventory?.modules || {},a.module)) return null
      const {symbols,...metadata}=b.inventory.modules[a.module]
      if (a.symbol !== undefined && !Object.hasOwn(symbols,a.symbol)) return null
      return {appSha256:b.inventory.appSha256, module:a.module, live:false, ...metadata,
        ...apiReference(topics,a.module,b.target),
        ...(['display','lvgl','lvgl_port','lcd_touch'].includes(a.module) ? displayGuidance(b) : {}),
        symbols:a.symbol === undefined ? symbols : {[a.symbol]:symbols[a.symbol]} }
    })
  tool('list_modules', 'Board-specific modules and symbol counts.', {}, (b,_,topics) =>
    Object.entries(b.modules).map(([name, items]) => ({ name, count: items.length, apiSource:apiReference(topics,name,b.target).apiSource })))
  tool('list_symbols', 'Public symbols of a module.', { module: z.string() }, (b, a) =>
    Object.hasOwn(b.modules, a.module) ? b.modules[a.module].map(signature) : null)
  const query = { query: z.string().trim().min(1) }
  const api = (b, a) => Object.values(b.modules).flat().find(s => s.id === a.query)
  tool('get_api', 'Exact public API such as mpython.motor.set_speed, or a module.', query, (b, a) =>
    Object.hasOwn(b.modules, a.query) ? b.modules[a.query].map(signature) : api(b, a))
  tool('get_dependencies', 'Required features, external hardware or files for API or example ID.', query, (b, a) =>
    api(b, a)?.requires ?? accessories(b).find(m => m.id === a.query) ?? b.examples.find(e => e.id === a.query)?.requires)
  tool('list_examples', 'Runnable examples for the selected board.', { module: z.string().optional() }, (b, a) =>
    b.examples.filter(e => !a.module || e.modules.includes(a.module)).map(({ code, ...item }) => item))
  tool('get_example', 'Retrieve a complete example by ID, path or title.', query, (b, a) =>
    b.examples.find(e => [e.id, e.path, e.title].includes(a.query)))
  tool('get_concept', 'Read a guide using its topic ID and language.', {
    topic: z.string(), lang: z.enum(['zh_CN', 'en']).default('zh_CN'),
  }, (b, a) => b.guides.find(g => g.id === a.topic && g.lang === a.lang))
  tool('search_docs', 'Search Chinese or English labels, symbols, pins, examples, resources and guides.', {
    ...query, limit: z.number().int().positive().max(50).default(12),
  }, (b, a) => {
    const items = [...features(b), ...accessories(b), ...Object.values(b.product || {}), ...b.peripherals, ...b.pins.map(p => ({ ...p, name: 'GPIO'+p.gpio })),
      ...b.examples.map(({ code, ...e }) => e), ...(b.photos || []), ...b.resources, ...Object.values(b.modules).flat(), ...b.guides]
    return items.filter(v => match(v, a.query)).slice(0, a.limit).map(item => {
      if (!item.body) return item
      const i = Math.max(0, item.body.toLowerCase().indexOf(a.query.toLowerCase()) - 90)
      return { ...item, body: item.body.slice(i, i + 360) }
    })
  })
  tool('compare_boards', 'Compare two board/profile combinations on the same firmware version.', {
    otherBoard: z.string(), otherProfile: z.string().default('standard'),
  }, (b, a) => {
    const other = records.get(JSON.stringify([a.firmwareVersion, a.otherBoard, a.otherProfile]))?.b
    return other && [summary(b), summary(other)]
  })
  return server
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const packs = process.argv.slice(2).map(path => JSON.parse(readFileSync(path, 'utf8')))
  await createLabplus(packs).connect(new StdioServerTransport())
}
