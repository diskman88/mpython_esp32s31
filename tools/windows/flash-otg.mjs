// SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
// SPDX-License-Identifier: Apache-2.0
// Local development builds only. Device Core owns the EV-MUX and ROM sessions.
import { execFileSync } from 'node:child_process'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { createDevice } from '../../host/device-core/src/index.js'
import { FirmwareFlashSession, firmwareSha256 } from '../../host/device-core/src/firmware.js'
import { openNodeRom, serialTransport } from '../../host/device-core/src/node.js'
import { prepareNodeRomPort } from '../../host/device-core/src/node_rom_port.js'

const board = 'LABPLUS_LEDONG_MAX_S31'
// IDF 6.1.1 partitions-16MiB-esp-vision.csv. Requalify before changing layouts.
const tableHash = '1c831e4f9c532e65734ef82da1e2f52004b7dde0b2de34c9c3000240a40dacb7'

async function localBuild (root) {
  const read = path => readFileSync(join(root, path))
  const config = read('CMakeCache.txt').toString()
  const manifest = JSON.parse(read('flasher_args.json'))
  const table = read('partition_table/partition-table.bin')
  if (!/^MICROPY_BOARD:\w+=LABPLUS_LEDONG_MAX_S31$/m.test(config) ||
      manifest.extra_esptool_args?.chip !== 'esp32s31' || manifest.app?.file !== 'esp-vision.bin' ||
      manifest.app.offset !== '0x10000' || manifest.app.encrypted !== 'false' ||
      manifest['partition-table']?.offset !== '0x8000' || await firmwareSha256(table) !== tableHash) {
    throw Error('Expected the Ledong Max 16 MiB factory build and partition table')
  }
  const bytes = read(manifest.app.file)
  if (bytes[0] !== 0xe9 || bytes.length > 0x87d000) throw Error('Invalid application image or size')
  const image = {
    evMuxVersion: 4, chipFamily: 0x3231, chipRevision: 0, bytes: bytes.length,
    offset: 0x10000, partitionSize: 0x87d000, sha256: await firmwareSha256(bytes),
    partitionTable: { offset: 0x8000, bytes: table.length, sha256: tableHash }
  }
  return { bytes, image }
}

// Windows may expose a composite child instance ID instead of the USB serial.
async function listSerial ({ signal } = {}) {
  signal?.throwIfAborted()
  const code = 'import json,serial.tools.list_ports as p;print(json.dumps([dict(path=x.device,vendorId=x.vid,productId=x.pid,location=x.location,serialNumber=x.serial_number) for x in p.comports()]))'
  return JSON.parse(execFileSync('python', ['-B', '-c', code], { encoding: 'utf8', windowsHide: true, timeout: 5000 }))
}

async function main ([port, root, flag, ...extra]) {
  if (!/^COM[1-9]\d*$/i.test(port) || !root || (flag !== undefined && flag !== '--write') || extra.length) {
    throw Error('Usage: node tools/windows/flash-otg.mjs COM<number> <build-dir> [--write]')
  }
  const { bytes, image } = await localBuild(root)
  console.log(board, image.bytes, 'bytes, SHA-256', image.sha256)
  const ports = (await listSerial()).filter(row => row.path.toUpperCase() === port.toUpperCase())
  const [usb] = ports
  if (ports.length !== 1 || usb.vendorId !== 0x303a || ![0x4003, 0x4023].includes(usb.productId) ||
      !usb.location || !usb.serialNumber) throw Error('Select a unique ESP-VISION USB-OTG runtime port')
  const mac = usb.serialNumber.replace(/[:-]/g, '').toLowerCase()
  if (!/^[0-9a-f]{12}$/.test(mac)) throw Error('Missing USB MAC serial')
  const device = createDevice({ transport: serialTransport({ serial: usb.path, role: 'usb' }) })
  try {
    await device.connect({ role: 'usb', probeRepl: false, autoBaud: false, timeout: 5000 })
    const { identity, runtime } = await device.inspect({ fields: ['identity', 'runtime'] })
    if (identity?.board !== board || identity.deviceId !== mac) throw Error('Unexpected board or USB identity')
    console.log(usb.path, identity.firmwareVersion, runtime?.state)
    if (runtime?.scriptRunning !== false) throw Error('Stop the running script before updating')
  } finally { await device.disconnect() }
  if (!flag) return console.log('Preflight only. ROM and installed layout checks run with --write.')

  const expectedIdentity = { mac, location: usb.location }
  const loader = openNodeRom({ port: usb.path }, {
    listSerial, preparePort: params => prepareNodeRomPort({ ...params, expectedIdentity }, { listSerial })
  })
  const session = new FirmwareFlashSession(loader, image, { mode: 'update' })
  try {
    await session.connect(bytes)
    if (loader.chipMac !== mac) throw Error('Unexpected ROM identity')
    console.log('ROM', loader.port, loader.chipName)
    const result = await session.flash(bytes, { onPhase: phase => console.log(phase) })
    if (!result.verified) throw Error('Application verification failed')
    console.log('Application verified. Recheck the runtime port after reboot.')
  } finally { await session.disconnect() }
}

main(process.argv.slice(2)).catch(error => {
  console.error(error.code ?? 'ERROR', error.message)
  process.exitCode = 1
})
