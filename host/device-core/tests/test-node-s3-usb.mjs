// SPDX-FileCopyrightText: 2026 Labplus
// SPDX-License-Identifier: Apache-2.0
import test from 'node:test'
import assert from 'node:assert/strict'
import { bindS3, bindS3Rom, selectS3, verifyS3 } from '../src/node_s3_usb.js'
import { prepareNodeRomPort } from '../src/node_rom_port.js'

const identity = { deviceId: 'aabbccddeeff', board: 'LABPLUS_LEDONG_V2_S3', firmwareVersion: 'v2' }
const runtime = { vendorId: 0x303a, productId: 0x1001, serialNumber: identity.deviceId, location: '1-11:x.0', path: 'COM10' }
const rom = { ...runtime, path: 'COM8', serialNumber: 'AA:BB:CC:DD:EE:FF', location: '1-11:1.0' }
const deps = { platform: 'linux', listSerial: async () => [runtime], serialTransport: x => x, sleep: async () => {} }

test('S3 USB parent identity replaces Windows composite interface ID', async () => {
  const binding = await bindS3('COM10', identity, null, { platform: 'win32',
    listSerial: async () => [{ ...runtime, serialNumber: '6&abcdef&0' }],
    execFile: async () => ({ stdout: JSON.stringify(runtime) }) })
  assert.equal(binding.mac, identity.deviceId)
  assert.equal(binding.location, '1-11')
  assert.equal(selectS3([runtime], binding, false), undefined)
  assert.equal(selectS3([rom], binding, true), undefined)
  assert.throws(() => selectS3([rom, rom], binding, false), { code:'ROM_PORT_AMBIGUOUS' })
  for (const change of [{ location: '1-12' }, { serialNumber: 'aa:bb:cc:dd:ee:22' }]) {
    assert.throws(() => selectS3([{ ...rom, ...change }], binding, false), { code:'ROM_RUNTIME_IDENTITY_MISMATCH' })
  }
})

for (const productId of [0x1001, 0x4003]) test(`S3 PID ${productId} to ROM and back to CDC + MSC`, async () => {
  const runtime = { ...rom, productId, path: 'COM10', serialNumber: identity.deviceId, location: '1-11:x.0' }
  const s3 = await bindS3(runtime.path, identity, null, deps)
  let commands = 0, closed = 0
  const scans = [[runtime], [runtime], [], [rom], [rom], [], [{ ...runtime, productId: 0x4003, path: 'COM19' }]]
  const hooks = { ...deps, listSerial: async () => scans.shift(), createDevice: () => ({
    connect: async options => { assert.equal(options.probeRepl, !commands); return { identity, capabilities: { sinks: [{ id:'usb', owner:true, ready:true, kind:'usb_otg_cdc', state:'active' }] } } },
    control: async () => { commands++; return { ok:true, operation:'bootloader', outcome:'unknown' } },
    disconnect: async () => { closed++ },
  }) }
  const selected = await prepareNodeRomPort({ port: runtime.path, s3 }, hooks)
  assert.equal(selectS3([{ ...rom, productId: 0x4003 }], s3, false), undefined)
  assert.equal(selected.port, 'COM8')
  assert.equal(selected.expectedMac, identity.deviceId)
  assert.equal(await verifyS3(s3, 'v2', {}, hooks), 'COM19')
  assert.equal(commands, 1)
  assert.equal(closed, 2)
})

test('never confirm wrong runtime or replay writes on timeout', async () => {
  const binding = await bindS3(runtime.path, identity, null, deps)
  for (const change of [{ board: 'other' }, { firmwareVersion: 'v1' }, { deviceId: '000000000000' }]) {
    await assert.rejects(verifyS3(binding, 'v2', {}, { ...deps, createDevice: () => ({
      connect: async () => ({ identity: { ...identity, ...change } }), disconnect: async () => {},
    }) }), { code: 'RUNTIME_IDENTITY_MISMATCH' })
  }
  let clock = 0
  await assert.rejects(verifyS3(binding, 'v2', {timeout:10}, { ...deps, listSerial: async () => [rom], now: () => ++clock }),
    { code:'RUNTIME_RECONNECT_TIMEOUT' })
})

test('manual S3 ROM requires a USB Serial/JTAG MAC and location', () => {
  const bind = row => bindS3Rom([row], row.path, identity.board)
  const binding = bind(rom)
  assert.equal(binding.mac, identity.deviceId)
  assert.equal(binding.location, '1-11')
  for (const row of [runtime, { ...rom, productId: 0x4003 }, { ...rom, location: '' }]) {
    assert.throws(() => bind(row), { code: 'ROM_PORT_IDENTITY_REQUIRED' })
  }
})
