// SPDX-FileCopyrightText: 2026 Labplus
// SPDX-License-Identifier: Apache-2.0
import { execFile } from 'node:child_process'
import { promisify } from 'node:util'
import { setTimeout as delay } from 'node:timers/promises'
import { createDevice } from './index.js'
import { listSerial } from './node_inventory.js'
import { serialTransport } from './node_transport.js'

const failure = (code, message) => Object.assign(new Error(message), { code })
const mac = s => typeof s === 'string' ? s.replace(/[:-]/g, '').toLowerCase() : ''
const socket = s => s?.trim().replace(/:(?:\d+|x)\.\d+$/i, '')
const native = p => p.vendorId === 0x303a && [0x1001, 0x4003].includes(p.productId)
// Windows composite CDC interface IDs can be instance IDs, not USB serials.
// Use an input-free, read-only query. Never interpolate port or device strings.
const query = String.raw`
$ErrorActionPreference = 'Stop'
Get-PnpDevice -PresentOnly -Class Ports | Where-Object { $_.InstanceId -match '^USB\\VID_303A&PID_(1001|4003)(&|\\)' } | ForEach-Object {
  $key = Get-ItemProperty -ErrorAction SilentlyContinue -LiteralPath ('HKLM:\SYSTEM\CurrentControlSet\Enum\' + $_.InstanceId + '\Device Parameters')
  $prop = Get-PnpDeviceProperty -ErrorAction SilentlyContinue -InstanceId $_.InstanceId -KeyName DEVPKEY_Device_Parent,DEVPKEY_Device_LocationPaths
  $parent = ($prop | Where-Object KeyName -eq DEVPKEY_Device_Parent).Data
  $loc = ($prop | Where-Object KeyName -eq DEVPKEY_Device_LocationPaths).Data
  if ($key.PortName -and $parent -match '^USB\\VID_303A&PID_(1001|4003)\\' -and $loc) {
    [pscustomobject]@{path=$key.PortName;serialNumber=$parent.Split('\')[-1];location=(@($loc)[0] -replace '#USBMI\(\d+\)$','')} | ConvertTo-Json -Compress
  }
}`

export async function s3Ports({ signal, timeout = 5000 } = {}, deps = {}) {
  const ports = (await (deps.listSerial ?? listSerial)({ signal, timeout })).filter(native)
  if (!ports.length || (deps.platform ?? process.platform) !== 'win32') return ports
  const { stdout } = await (deps.execFile ?? promisify(execFile))('powershell.exe',
    ['-NoProfile', '-NonInteractive', '-Command', query], { windowsHide: true, signal, timeout })
  const rows = stdout.trim().split(/\r?\n/).filter(Boolean).map(line => JSON.parse(line))
  return ports.flatMap(port => rows.filter(row => row.path === port.path).map(row => ({ ...port, ...row })))
}

export async function bindS3(port, identity, signal, deps = {}) {
  const rows = (await s3Ports({ signal }, deps)).filter(p => p.path.toUpperCase() === port.toUpperCase())
  const id = mac(identity.deviceId)
  if (rows.length !== 1 || !/^[a-f0-9]{12}$/.test(id) || mac(rows[0].serialNumber) !== id || !socket(rows[0].location)) {
    throw failure('ROM_PORT_IDENTITY_REQUIRED', 'Cannot bind the connected S3 to one USB serial and physical location')
  }
  return { mac: id, location: socket(rows[0].location), board: identity.board, port }
}

export function bindS3Rom(ports, port, board) {
  const rows = ports.filter(p => p.path.toUpperCase() === port.toUpperCase())
  const row = rows[0]
  const binding = { mac: mac(row?.serialNumber), location: socket(row?.location), board, port }
  if (rows.length !== 1 || !binding.location || selectS3(ports, binding, false) !== row) {
    throw failure('ROM_PORT_IDENTITY_REQUIRED', 'Select the S3 ROM USB Serial/JTAG port with BOOT released')
  }
  return binding
}

export function selectS3(ports, binding, runtime) {
  const candidates = ports.filter(p => native(p) && (mac(p.serialNumber) === binding.mac || socket(p.location) === binding.location))
  if (candidates.some(p => mac(p.serialNumber) !== binding.mac || socket(p.location) !== binding.location)) {
    throw failure('ROM_RUNTIME_IDENTITY_MISMATCH', 'Conflicting USB serial or physical socket')
  }
  if (candidates.length > 1) throw failure('ROM_PORT_AMBIGUOUS', 'Multiple ports match the selected S3')
  const p = candidates[0]
  // These boards use compact serials in TinyUSB and colon-separated MACs in ROM.
  // The format selects a candidate only. EV-MUX or the ROM must verify identity.
  if (p && (runtime || p.productId === 0x1001) && (runtime ? /^[a-f\d]{12}$/i : /^(?:[a-f\d]{2}:){5}[a-f\d]{2}$/i).test(p.serialNumber)) return p
}

export async function verifyS3(binding, version, { signal, timeout = 15000 } = {}, deps = {}) {
  const now = deps.now ?? Date.now
  const deadline = now() + timeout
  let last
  while (now() < deadline) {
    signal?.throwIfAborted()
    const p = selectS3(await s3Ports({ signal, timeout: Math.max(1, deadline - now()) }, deps), binding, true)
    if (p && now() < deadline) {
      const dev = (deps.createDevice ?? createDevice)({ transport: (deps.serialTransport ?? serialTransport)({ serial: p.path, role: 'usb' }) })
      let connected
      try {
        connected = await dev.connect({ role: 'usb', probeRepl: false, autoBaud: false, signal, timeout: Math.min(3000, deadline - now()) })
      } catch (error) { last = error }
      finally { await dev.disconnect() }
      if (connected) {
        const id = connected.identity
        if (mac(id?.deviceId) !== binding.mac || id.board !== binding.board || id.firmwareVersion !== version) {
          throw failure('RUNTIME_IDENTITY_MISMATCH', 'Runtime MAC, board or firmware version differs from the update target')
        }
        return p.path
      }
    }
    await (deps.sleep ?? delay)(200, undefined, { signal })
  }
  throw failure('RUNTIME_RECONNECT_TIMEOUT', last?.message ?? 'Firmware written. Release BOOT, reset once and inspect the new runtime port.')
}
