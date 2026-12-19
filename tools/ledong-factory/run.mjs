// SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
// SPDX-License-Identifier: Apache-2.0
import { createDevice } from '../../host/device-core/src/index.js'
import { checkHardware, parseArgs, serialTransport } from '../../host/device-core/tests/hardware-check.mjs'
import { readFile, mkdir, writeFile } from 'node:fs/promises'
import { randomBytes } from 'node:crypto'
import { createInterface } from 'node:readline/promises'
import { fileURLToPath } from 'node:url'
import { join, resolve } from 'node:path'
import { tmpdir } from 'node:os'
import { parseArgs as parse } from 'node:util'

// ESP_VISION_BOARD_TYPE in boards/LABPLUS_LEDONG_MAX_S31/boardconfig.h.
const board = 'LABPLUS_LEDONG_MAX_S31'
const source = await readFile(new URL('./probes.py', import.meta.url), 'utf8')
const [imports, ...functions] = source.replaceAll('\r\n', '\n').split(/(?=^def [a-z]+\()/m)
const probes = new Map(functions.map(body => [body.match(/^def (\w+)/)[1], body]))

// Never infer success from a clean transport exit. MicroPython can print a
// traceback on a successful execute, including during peripheral cleanup.
export function program(name, tag) {
  const fn = /^M[12]$/.test(name) ? 'motor' : name
  if (!probes.has(fn)) throw new Error('Unknown probe')
  return imports + probes.get(fn) + `
import json
try:
    try:
        value = ${fn}(${fn === 'motor' ? name[1] : ''})
    finally:
        board.deinit()
    result = [True, value]
except Exception as exc:
    result = [False, str(exc)[:320]]
print("${tag}" + json.dumps(result))
`
}

export function decode(run, tag) {
  const rows = run.output?.split(/\r?\n/).filter(line => line.startsWith(tag)) ?? []
  if (!run.ok || run.outputTruncated || rows.length !== 1 || run.output.includes('Traceback (most recent call last)')) {
    throw new Error('Missing or invalid probe result')
  }
  const data = JSON.parse(rows[0].slice(tag.length))
  if (!Array.isArray(data) || data.length !== 2 || typeof data[0] !== 'boolean') throw new Error('Invalid result')
  return data
}

const steps = [
  ['memory'], ['bus'], ['motion'], ['pressure'], ['magnetic'], ['light'], ['battery'], ['reader'],
  ['wifi', '周围有测试 AP，允许扫描 Wi-Fi'],
  ['card', '将测试卡贴近读卡区域并保持'],
  ['button', '开始后按下并松开 A 键'],
  ['shade', '开始后遮住光线传感器再移开'],
  ['lcd', '观察屏幕', '红绿蓝白黑依次显示且无异常'],
  ['touch', '依次点击四角和中心的白色方块'],
  ['camera', '镜头对准测试图，允许在板上预览', '画面清晰、颜色正确且有刷新'],
  ['microphone', '开始后对麦克风说话或拍手'],
  ['speaker', '准备听提示音', '听到了清晰的提示音'],
  ['loopback', '已断开其他外设，GPIO42-GPIO43、GPIO44-GPIO45、GPIO46-GPIO47 各串 1 kΩ，仅连接信号线'],
  ['M1', 'M1 已固定、空载且转轴周围安全，允许启动', '仅 M1 正转、停止、反转、停止'],
  ['M2', 'M2 已固定、空载且转轴周围安全，允许启动', '仅 M2 正转、停止、反转、停止'],
]

export async function runSteps(device, station, ask, record, signal) {
  let readerOK = false
  for (const [name, ready, verify] of steps) {
    signal?.throwIfAborted()
    if (name === 'card' && !readerOK) {
      record(name, 'SKIP', 'RFID initialization failed')
      continue
    }
    if (ready && (!station || !await ask(name, ready))) {
      record(name, 'SKIP')
      continue
    }
    signal?.throwIfAborted()
    const tag = 'S31_' + randomBytes(8).toString('hex')
    const result = await device.python.execute({
      source: program(name, tag), timeout: 40000, maxOutputChars: 2048, signal,
    })
    const [ok, data] = decode(result, tag)
    if (name === 'reader') readerOK = ok
    const accepted = ok && (!verify || await ask(name, verify))
    record(name, accepted ? 'PASS' : 'FAIL', data)
    if (name.startsWith('M') && !accepted) throw new Error('Check motor stop before continuing')
  }
}

export function verdict(rows) {
  if (rows.some(r => r.status === 'FAIL')) return 'FAIL'
  const required = ['inspect', 'python', 'storage', 'write-read', 'file-cleanup', ...steps.map(s => s[0])]
  return required.every(name => rows.some(r => r.name === name && r.status === 'PASS')) ? 'PASS' : 'INCOMPLETE'
}

async function main() {
  const { values: opts } = parse({ options: {
    serial: { type: 'string' }, station: { type: 'boolean' }, out: { type: 'string' },
    help: { type: 'boolean' }, firmware: { type: 'string' },
  } })
  if (opts.help || !opts.serial) {
    console.log('node tools/ledong-factory/run.mjs --serial PORT [--station] [--firmware VERSION] [--out DIRECTORY]')
    if (!opts.help) process.exitCode = 2
    return
  }
  if (opts.station && !process.stdin.isTTY) throw new Error('--station requires an interactive terminal')
  const folder = opts.out ?? join(process.env.ESP_VISION_WORK_DIR || join(tmpdir(), 'esp-vision'), 'factory')
  await mkdir(folder, { recursive: true })
  const report = { started: new Date().toISOString(), station: !!opts.station, rows: [] }
  const record = (name, status, data) => {
    report.rows.push({ name, status, data })
    console.log(status.padEnd(5), name, JSON.stringify(data) ?? '')
  }
  const ctrl = new AbortController()
  const cancel = () => ctrl.abort()
  process.once('SIGINT', cancel)
  const rl = opts.station ? createInterface({ input: process.stdin, output: process.stdout }) : null
  rl?.on('SIGINT', cancel)
  const signal = ctrl.signal
  const ask = async (name, message) => {
    const answer = await rl.question(`[${name}] ${message}？输入 y 确认，其他键否：`, { signal })
    return answer.trim().toLowerCase() === 'y'
  }
  const args = parseArgs(['--serial', opts.serial, '--role', 'usb', '--expect-board', board, '--write',
    ...(opts.firmware ? ['--expect-firmware-version', opts.firmware] : [])])
  try {
    console.log('请保持板子静止。测试会中断当前 Python 程序，使用临时文件校验 Flash。')
    await checkHardware(args, { signal, report: row => {
      if (row.identity) {
        const { deviceId, firmwareVersion, board } = row.identity
        report.identity = { deviceId, firmwareVersion, board }
      }
      record(row.check, row.ok ? 'PASS' : 'FAIL', row.bytes ?? row.flash)
    } })
    const d = createDevice({ transport: serialTransport(args) })
    try {
      await d.connect({ role: 'usb', timeout: 10000, signal })
      const { identity: i } = await d.inspect({ fields: ['identity'], signal })
      if (!i.deviceId || i.deviceId !== report.identity.deviceId || i.board !== board ||
          i.firmwareVersion !== report.identity.firmwareVersion) throw new Error('Device changed')
      await runSteps(d, opts.station, ask, record, signal)
    } finally {
      await d.disconnect()
    }
  } catch (err) {
    record('session', 'FAIL', err.code ?? err.message)
  } finally {
    process.removeListener('SIGINT', cancel)
    rl?.close()
    report.finished = new Date().toISOString()
    report.result = verdict(report.rows)
    const id = (report.identity?.deviceId || 'unknown').replace(/[^a-zA-Z0-9_-]/g, '_')
    const path = join(folder, id + '-' + Date.now() + '-' + randomBytes(3).toString('hex') + '.json')
    await writeFile(path, JSON.stringify(report, null, 2) + '\n', { flag: 'wx' })
    console.log(report.result, path)
    process.exitCode = report.result === 'PASS' ? 0 : report.result === 'FAIL' ? 1 : 2
  }
}

if (process.argv[1] && fileURLToPath(import.meta.url) === resolve(process.argv[1])) await main()
