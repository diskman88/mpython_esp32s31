// SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
// SPDX-License-Identifier: Apache-2.0
// Separate Labplus service shared by stdio and Streamable HTTP.
import { searchKnowledge } from './labplus-search.mjs'
import { existsSync, readFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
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
    examples: board.examples.filter(e => e.modules.some(m => ['display', 'lvgl_port', 'lpui'].includes(m))).map(e => e.id),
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
  const lpui = scene.startsWith('lpui_')
  const camera = scene === 'camera' || scene === 'camera_widgets' || scene === 'lpui_camera'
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
  if (lpui && !has('display.lpui')) return unavailable('display.lpui')
  if (camera && !has('camera')) return unavailable('camera')
  if (scene === 'qr' && !has('graphics.qrcode')) return unavailable('graphics.qrcode')
  if (scene === 'photo' && !board.modules.image?.some(s => s.name === 'load')) return unavailable('image.load')
  if (scene === 'raw_touch' && !has('display.touch')) return unavailable('display.touch')

  const owner = widgets || (!lpui && active === 'lvgl' && scene !== 'raw_touch') ? 'lvgl' : 'display'
  const lv = owner === 'lvgl'
  const lesson = id => [id, 'z20_' + id, 'v3_' + id, 'v2_' + id].find(key => examples.has(key)) || id
  const example = lv ? (camera ? 'lvgl_camera' : widgets ? (examples.has('lvgl_controls') ? 'lvgl_controls' : lesson('lvgl_buttons')) : null)
    : ({ raw_touch: 'touch', photo: 'image_load' }[scene] || lesson(scene))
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
    refresh: lpui ? 'screen.update()' : lv ? (widgets && !camera ? 'Update widget properties' : 'Use a persistent RGB565 lv.canvas and invalidate it')
      : 'lcd.write(img)',
    cleanup: ['reuse', 'inspect'].includes(action) ? [] : lpui ? ['screen.deinit()'] : lv ? ['lvgl_port.deinit()']
      : scene === 'raw_touch' ? ['tp.deinit()', 'lcd.deinit()'] : ['lcd.deinit()'],
  }
}

const summary = ({ id, target, profile, name, nameEn, chip, capabilities, disabled, capabilityBasis, inventory, features = [] }) =>
  ({ id, target, profile, name, nameEn, chip, capabilities, disabled, capabilityBasis, appSha256:inventory?.appSha256, live:false,
    states: Object.fromEntries(features.map(f => [f.id, f.status])) })
const signature = ({ id, signatures }) => ({ id, signatures })
const match = (value, query) => JSON.stringify(value).toLowerCase().includes(query.toLowerCase())

export function createLabplus(packs) {
  return labplusFactory(packs)()
}

export function labplusFactory(packs) {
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
  return () => createServer(packs, records)
}

function createServer(packs, records) {
  const server = new McpServer({ name: 'labplus-knowledge', version: '1.1.0' })
  const json = (value, isError = false) => ({ isError, content: [{ type: 'text', text: JSON.stringify(value) }] })
  const inventory = () => Array.from(records.values(), ({ b, pack }) => ({
    firmwareVersion: pack.firmwareVersion, snapshotVersion: pack.snapshotVersion,
    board: b.id, target: b.target, profile: b.profile, name: b.name, nameEn: b.nameEn, aliases:b.aliases, basis:b.capabilityBasis, appSha256:b.inventory?.appSha256,
  }))
  server.tool('list_firmware_versions', 'Exact catalog versions and board profiles.', {}, async () =>
    json({ firmwareVersions: [...new Set(packs.map(p => p.firmwareVersion))], snapshots: inventory() }))
  server.tool('list_boards', 'List Labplus boards. Use these exact IDs and firmware versions.', {
    firmwareVersion: z.string().optional(),
    query: z.string().trim().min(1).optional().describe('Board ID, product name or alias'),
  }, async ({ firmwareVersion, query }) => json(inventory().filter(row =>
    (!firmwareVersion || row.firmwareVersion === firmwareVersion) &&
    (!query || [row.board, row.name, row.nameEn, ...(row.aliases || [])]
      .some(label => label?.toLowerCase().includes(query.toLowerCase()))))))
  const selection = {
    board: z.string(), firmwareVersion: z.string(), profile: z.string().default('standard'),
    snapshotVersion: z.string().optional(), target: z.string().optional(),
    appSha256: z.string().regex(/^[a-f0-9]{64}$/i).optional(),
  }
  function tool(name, description, fields, fn) {
    server.tool(name, description, { ...selection, ...fields }, async args => {
      const entry = records.get(JSON.stringify([args.firmwareVersion, args.board, args.profile]))
      if (!entry || (args.target !== undefined && args.target !== entry.b.target) ||
          (args.appSha256 !== undefined && args.appSha256.toLowerCase() !== entry.b.inventory?.appSha256?.toLowerCase()) ||
          (args.snapshotVersion !== undefined && args.snapshotVersion !== entry.pack.snapshotVersion)) {
        return json({ code: 'BOARD_OR_VERSION_MISMATCH' }, true)
      }
      const { b, pack } = entry
      const snapshot = { board: b.id, target: b.target, profile: b.profile, firmwareVersion: pack.firmwareVersion,
        appSha256: b.inventory?.appSha256, snapshotVersion: pack.snapshotVersion, sourceCommit: pack.sourceCommit }
      const result = fn(b, args, pack.wikiTopics)
      return json({ snapshot, result: result ?? { available: false, reason: 'Not documented for this board and profile' } })
    })
  }
  tool('get_programming_guide', 'Read before coding. Omit topics for general guidance and availableTopics. Request relevant topics together. Use concept with get_concept and example with get_example. Static reference only.', {
    topics: z.array(z.string().trim().min(1)).min(1).max(32).optional(),
    lang: z.enum(['zh_CN', 'en']).default('zh_CN'),
  }, (b, { topics = ['general'], lang }) => {
    if (!b.programmingGuide?.length) return null
    const availableTopics = [...new Set(b.programmingGuide.map(s => s.topic))]
    const requested = new Set(topics)
    const sections = b.programmingGuide.filter(s => requested.has(s.topic))
      .map(s => ({ topic: s.topic, text: s[lang], concept: s.concept, example: s.example }))
    return {
      available: sections.length > 0, live: false, basis: b.capabilityBasis, lang, availableTopics,
      unavailableTopics: [...requested].filter(topic => !availableTopics.includes(topic)), sections,
    }
  })
  tool('list_assets', 'Find MP3, speech and inference files for this exact board build. Check target, SHA-256 and free space before copying. API availability does not guarantee sufficient RAM.', {
    category: z.string().optional(), id: z.string().optional(),
  }, (b, args) => {
    if (!b.assets) return null
    return b.assets.filter(item => (!args.id || item.id === args.id) &&
      (!args.category || item.category === args.category || item.category.startsWith(args.category + '/')))
  })
  tool('get_board', 'Product, peripherals, storage and display selection. Check displayGuidance before generating LCD or LVGL code.', {}, b => ({
    ...summary(b), ...displayGuidance(b),
    ...(b.assets ? { assetTool: 'list_assets', categories: [...new Set(b.assets.map(a => a.category))] } : {}),
    product: b.product, photos: b.photos || [], summary: b.summary, resources: b.resources, start: b.start, partitions: b.partitions,
  }))
  tool('plan_display', 'Select one LCD owner before writing UI code. For LPUI use lpui_dashboard for general widgets or the matching lpui_* scene. Infer other scenes from the requested effect. Supply active from code or a verified observation, and uses for simultaneous resources in the proposed code. Static only.', {
    scene: z.enum(['offscreen', 'drawing', 'photo', 'qr', 'camera', 'raw_touch', 'widgets', 'camera_widgets',
      'lpui_dashboard', 'lpui_camera', 'lpui_sheet', 'lpui_game', 'lpui_player']),
    active: z.enum(['none', 'display', 'lvgl', 'unknown']).default('unknown'),
    uses: z.array(z.enum(['display', 'raw_touch', 'lvgl'])).default([]),
  }, planDisplay)
  tool('get_capabilities', 'Configured and disabled features. Runtime presence is separate.', {}, b =>
    ({ ...summary(b), features: b.features || [], modules: Object.keys(b.modules) }))
  const features = b => b.features || []
  const accessories = b => b.externalModules || []
  const moduleId = { id: z.string().min(1) }
  const byId = (b, a) => {
    const cameras = accessories(b).filter(m => m.camera)
    const term = a.id.trim().toLowerCase()
    const byChip = cameras.filter(m => m.id.toLowerCase() === term ||
      m.camera.processor.toLowerCase() === term || m.aliases?.some(label => label.toLowerCase() === term))
    if (byChip.length > 1) throw new Error('Ambiguous camera. Specify the camera processor and product version.')
    const exact = accessories(b).find(m => m.id === a.id || (m.camera &&
      [m.camera.family, m.camera.processor, m.camera.version].join('/').toLowerCase() === term))
    if (exact) return exact
    const normalize = value => value.normalize('NFKC').replace(/\s+/g,'').toLowerCase()
    const products = accessories(b).flatMap(m => (m.products || [])
      .filter(p => normalize(p.name) === normalize(term))
      .map(product => ({ ...m, product })))
    if (products.length === 1) return products[0]
    const names = accessories(b).filter(m => [m.name, ...(m.aliases || [])]
      .some(label => label.toLowerCase() === a.id.trim().toLowerCase()))
    return names.length === 1 ? names[0] : undefined
  }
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
  tool('get_external_module', 'External driver, API and candidate connectors by module ID, name or exact alias.', moduleId, byId)
  tool('find_modules_by_capability', 'Accessories providing a capability ID.', moduleId,
    (b,a) => accessories(b).filter(m => m.provides.includes(a.id)))
  const mode = z.enum(['digital_in','digital_out','adc','pwm']).optional()
  const softI2c = z.boolean().optional().describe('Use a declared machine.SoftI2C pair instead of a hardware controller.')
  const address = z.number().int().min(8).max(119).optional()
  const placement = z.object({ id:z.string(), port:z.string(), mode, softI2c, address:z.number().int().min(0).max(127).optional() })
  const occupied = z.array(placement).default([])
  const pin = z.union([z.number().int().nonnegative(), z.string().trim().regex(/^(?:P|GPIO|IO)?(?:0|[1-9][0-9]*)$/i)])
  function lookup(b, ref) {
    const label=String(ref).toUpperCase()
    const gpio=label.startsWith('P') ? b.pinMap?.[label] : Number(label.replace(/^(GPIO|IO)/,''))
    return (b.pins || []).find(p => p.gpio === gpio)
  }
  const occupiedPins = z.array(pin).default([])
  const busName = (port, software) => software ? `SoftI2C(${port.i2c.scl},${port.i2c.sda})` : port.bus
  // Encoded UART routes carry host direction and may span logical pairs on edge connectors.
  function uartRoute(b,m,tx,rx) {
    const out=lookup(b,tx), input=lookup(b,rx)
    const usable=(p,role)=>p && !p.reserved && p.capabilities.includes('uart') && p.capabilities.includes(role)
    if (!m?.uartRouting || !usable(out,'digital_out') || !usable(input,'digital_in') || out.gpio===input.gpio) return null
    const pins=[out.port,input.port]
    const connector=m.candidatePorts.find(k=>pins.every(p=>b.ports[k].pins.includes(p)))
    if (m.uartRouting==='connector' && !connector) return null
    return {port:'UART:'+out.gpio+'/'+input.gpio,tx:out.gpio,rx:input.gpio,pins,connector:connector ?? null}
  }
  function conflicts(b, placements, reserved) {
    const issues = [], used = new Set(), addresses = new Set(b.occupiedAddresses || [])
    const pins = new Map(), routes = new Map()
    for (const gpio of reserved) {
      const p = lookup(b,gpio)
      if (!p) issues.push({ gpio, reason:'UNKNOWN_PIN' })
      else pins.set(p.port, null)
    }
    for (const entry of placements) {
      const m = byId(b,entry)
      const pair=/^UART:([0-9]+)\/([0-9]+)$/.exec(entry.port)
      const route=pair && uartRoute(b,m,pair[1],pair[2])
      if ((!route && !m?.candidatePorts.includes(entry.port)) || (entry.mode &&
          !m.options?.some(o => o.modes.includes(entry.mode) && o.candidatePorts.includes(entry.port)))) {
        issues.push({ ...entry, reason:'UNKNOWN_MODULE_OR_PORT' })
        continue
      }
      const port = route || b.ports[entry.port]
      if (entry.softI2c && (m.hardwareI2cOnly || m.interface !== 'i2c' || !port.softI2c || !b.capabilities?.includes('bus.soft_i2c'))) {
        issues.push({ ...entry, reason:'SOFT_I2C_UNAVAILABLE' })
        continue
      }
      const bus = m.interface === 'i2c' ? busName(port,entry.softI2c) : null
      if (bus) {
        const wiring = port.i2c ? [port.i2c.scl, port.i2c.sda] : port.pins
        const pair = wiring.join(',')
        if (routes.has(bus) && routes.get(bus) !== pair) {
          issues.push({ ...entry, bus, reason:'I2C_BUS_PIN_CONFLICT' })
        }
        routes.set(bus, pair)
        const addr = entry.address ?? m.address
        if (addr == null || (m.selectableAddress ? addr < 8 || addr > 119 : addr !== m.address)) {
          issues.push({ ...entry, reason:'UNVERIFIED_ADDRESS' })
        }
        for (const value of [addr, ...(m.extraAddresses || [])]) {
          const key = bus + ':' + value
          if (addresses.has(key)) issues.push({ ...entry, reason:'I2C_ADDRESS_IN_USE' })
          addresses.add(key)
        }
      }
      // A plug consumes a connector. Separate I2C connectors can share the same bus.
      if (used.has(entry.port) || port.pins.some(p => pins.has(p) && (!bus || pins.get(p) !== bus))) {
        issues.push({ ...entry, reason:'PORT_OR_PIN_IN_USE' })
      }
      used.add(entry.port)
      for (const p of port.pins) pins.set(p, bus)
    }
    return issues
  }
  tool('check_resource_conflicts', 'Static port, pin and bus conflicts only. No live detection or electrical approval.',
    { placements:z.array(placement).min(1), occupiedPins }, (b,a) => ({ conflicts:conflicts(b,a.placements,a.occupiedPins), live:false }))
  tool('find_available_ports', 'Pass occupied modules and other busy GPIOs in occupiedPins. For configurable UART use optional host tx/rx labels or GPIOs and copy uartRoutes[].port into placements. For I2C prefer fixed, then alternate hardware, then SoftI2C. Verify wiring separately.',
    { ...moduleId, mode, address, occupied, occupiedPins, softI2c, tx:pin.optional(), rx:pin.optional() }, (b,a) => {
      const m=byId(b,a)
      if (!m) return null
      if (m.selectableAddress && a.address == null) {
        return {status:'conditional',live:false,candidatePorts:[],askUserFor:['address'],
          instruction:'Confirm the 7-bit switch address and retry with address.'}
      }
      const available=(port,software) =>
        !conflicts(b,[...a.occupied,{id:m.id,port,mode:a.mode,address:a.address,softI2c:software}],a.occupiedPins).length
      const candidatePorts=a.softI2c ? [] : m.candidatePorts.filter(port => available(port,false))
      const result={ status:m.status, live:false, candidatePorts }
      if (m.uartRouting) {
        const uartRoutes=[]
        const requested=a.tx!=null || a.rx!=null
        const add=(tx,rx)=>{
          const route=uartRoute(b,m,tx,rx)
          if (route && !a.softI2c && available(route.port,false)) uartRoutes.push(route)
        }
        if (!requested) {
          for (const key of candidatePorts) add(...b.ports[key].pins)
        }
        if (requested || !uartRoutes.length) {
          const refs=b.pins.map(p=>p.gpio)
          for (const tx of a.tx==null?refs:[a.tx]) {
            for (const rx of a.rx==null?refs:[a.rx]) {
              add(tx,rx)
              if (!requested && uartRoutes.length) break
            }
            if (!requested && uartRoutes.length) break
          }
        }
        const missing=m.uartRouting==='gpio' ? ['tx','rx'].filter(key=>a[key]==null) : []
        const prompt=missing.length ? {
          askUserFor:missing,
          instruction:'Ask for missing host pins before coding. Host TX connects to camera RX and host RX to camera TX. Candidate routes are not confirmed wiring.',
        } : {}
        return {...result,...prompt,candidatePorts:uartRoutes.map(r=>r.connector ?? r.port),uartRoutes,
          uartRouting:m.uartRouting,electricalVerified:m.electricalVerified}
      }
      if (m.interface !== 'i2c') return result
      const hardware=new Set(candidatePorts)
      if (a.softI2c !== false) {
        for (const port of m.candidatePorts) {
          if (!hardware.has(port) && available(port,true)) candidatePorts.push(port)
        }
      }
      const i2cRoutes=candidatePorts.map(port => {
        const software=!hardware.has(port)
        const bus=busName(b.ports[port],software)
        const i2c={...b.ports[port].i2c}
        if (software) delete i2c.controller
        const reuse=a.occupied.some(p => byId(b,p)?.interface === 'i2c' && busName(b.ports[p.port],p.softI2c) === bus)
        let setup=null
        if (!reuse && i2c.configurable) {
          const ctor=software?'machine.SoftI2C(':`machine.I2C(${i2c.controller}, `
          setup=`${ctor}scl=machine.Pin(${i2c.scl}), sda=machine.Pin(${i2c.sda}), freq=100000)`
        } else if (!reuse && bus === b.defaultI2cBus && b.modules.mpython?.some(s=>s.id==='mpython.i2c')) {
          setup='mpython.i2c()'
        }
        return {port,bus,...i2c,softI2c:software,reuse,setup}
      })
      return {...result, recommendedPort:candidatePorts[0] ?? null, i2cRoutes, electricalVerified:m.electricalVerified}
    })
  tool('check_module_compatibility', 'Check a proposed plug and declared resource use. Never assumes connection.',
    { ...moduleId, port:z.string(), mode, address, occupied, occupiedPins, softI2c }, (b,a) => {
      const m=byId(b,a)
      const issues=conflicts(b,[...a.occupied,{id:a.id,port:a.port,mode:a.mode,address:a.address,softI2c:a.softI2c}],a.occupiedPins)
      return { status:!m?'unknown':issues.length?'conflict':m.status, conflicts:issues,
        electricalVerified:m?.electricalVerified ?? false, live:false }
    })
  tool('resolve_pin', 'Resolve P labels through this board only. Bare numbers, IO and GPIO use native numbering. Pass the resulting gpio integer to drivers after checking reservations.', {pin}, (b,a) => lookup(b,a.pin))
  tool('check_pin_capability', 'Static general IO support. For I2C also check the complete pair with get_wiring.', {pin,mode:z.enum([...mode.unwrap().options,'i2c','soft_i2c','uart'])}, (b,a) => {
    const p=lookup(b,a.pin)
    const required = {adc:'pin.analog',pwm:'pin.pwm',digital_in:'pin.digital',digital_out:'pin.digital',i2c:'bus.i2c',soft_i2c:'bus.soft_i2c',uart:'bus.uart'}[a.mode]
    return { supported:!!(!p?.reserved && p?.capabilities?.includes(a.mode) && b.capabilities.includes(required)),
      pin:p, required, live:false }
  })
  tool('check_pin_conflicts', 'Check P labels and native GPIOs for duplicate, unknown or reserved pins.',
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
    pins: b.pins, pinMap:b.pinMap || {}, pinSemantics:b.pinSemantics, notes: b.wiring, interfaces: b.product?.interfaces || {}, ports: b.ports || {},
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
        ...(['display','lvgl','lvgl_port','lcd_touch','lpui'].includes(a.module) ? displayGuidance(b) : {}),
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
    api(b, a)?.requires ?? b.examples.find(e => e.id === a.query)?.requires ?? accessories(b).find(m => m.id === a.query))
  tool('list_examples', 'Examples for the selected board and profile. Check requires.files and requires.external before running.', { module: z.string().optional() }, (b, a) =>
    b.examples.filter(e => !a.module || e.modules.includes(a.module)).map(({ code, ...item }) => item))
  tool('get_example', 'Retrieve a complete example by ID, path or title.', query, (b, a) =>
    b.examples.find(e => [e.id, e.downloadPath, e.title].includes(a.query)) ??
    (b.examples.filter(e => e.path === a.query).length === 1 ? b.examples.find(e => e.path === a.query) : null))
  tool('get_concept', 'Read a guide using its topic ID and language.', {
    topic: z.string(), lang: z.enum(['zh_CN', 'en']).default('zh_CN'),
  }, (b, a) => b.guides.find(g => g.id === a.topic && g.lang === a.lang))
  tool('search_knowledge', 'Find relevant APIs, lessons, guides and enabled features by a Chinese or English task description. Ranked matches are suggestions. Verify exact IDs with get_api, get_example, get_concept or check_capability.', {
    query: z.string().trim().min(1).max(256),
    kind: z.enum(['example', 'api', 'guide', 'capability']).optional(),
    limit: z.number().int().positive().max(30).default(8),
  }, (b, a) => searchKnowledge(b, a.query, a.limit, a.kind))
  tool('search_docs', 'Search Chinese or English labels, symbols, pins, examples, resources and guides.', {
    ...query, limit: z.number().int().positive().max(50).default(12),
  }, (b, a) => {
    const items = [{ id:b.id, name:b.name, nameEn:b.nameEn, aliases:b.aliases }, ...features(b), ...accessories(b), ...Object.values(b.product || {}), ...b.peripherals, ...b.pins.map(p => ({ ...p, name: 'GPIO'+p.gpio })),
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

export function loadLabplus(paths) {
  return paths.map(path => {
    const pack = JSON.parse(readFileSync(path, 'utf8'))
    const catalog = resolve(dirname(path), '../../public/assets/catalog.json')
    if (!existsSync(catalog)) return pack
    const data = JSON.parse(readFileSync(catalog, 'utf8'))
    if (data.schemaVersion !== 1 || !Array.isArray(data.assets)) throw Error('Invalid asset catalog')
    for (const board of pack.boards) {
      if (!board.inventory) continue
      board.assets = data.assets.filter(item => {
        if (!board.capabilities.includes(item.capability)) return false
        const [module, ...member] = item.api.split('.')
        const symbol = board.inventory.modules[module]?.symbols[member.join('.')]
        return symbol && !['conditional', 'instance'].includes(symbol.evidence)
      }).map(item => {
        const examples = board.examples.filter(e => e.requires.files?.includes(item.target)).map(e => e.id)
        return { ...item, examples }
      })
    }
    return pack
  })
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  await createLabplus(loadLabplus(process.argv.slice(2))).connect(new StdioServerTransport())
}
