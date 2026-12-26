#!/usr/bin/env node
// SPDX-License-Identifier: Apache-2.0
import { execFileSync } from 'node:child_process'
import { cpSync, existsSync, mkdirSync, mkdtempSync, readFileSync, renameSync, writeFileSync } from 'node:fs'
import { createHash, randomUUID } from 'node:crypto'
import { join, resolve } from 'node:path'
import { homedir } from 'node:os'
import { configure } from './workbuddy.mjs'

const pkg = resolve(import.meta.dirname, '..')
const read = path => JSON.parse(readFileSync(path, 'utf8'))
const save = (path, data) => writeFileSync(path, JSON.stringify(data, null, 2) + '\n')
const { version } = read(join(pkg, 'package.json'))
const [command, client, ...args] = process.argv.slice(2)
const clients = ['codex', 'claude', 'workbuddy']
const usage = 'labplus install <codex|claude|workbuddy> --base-url https://HOST [--configure-workbuddy] [--dry-run]\nlabplus version|check-update|update|rollback|uninstall <client>\nlabplus device <client> <device-cli arguments>'
const fail = msg => { throw Error(msg) }
const sha = bytes => createHash('sha256').update(bytes).digest('hex')
const cli = 'cli/device-cli.mjs'
const id = 'labplus@labplus'
const env = { ...process.env, NO_COLOR: '1' }

function origin (text) {
  const url = new URL(text)
  if (url.origin !== text.replace(/\/$/, '') || (url.protocol !== 'https:' &&
    !(url.protocol === 'http:' && url.hostname === '127.0.0.1'))) fail('Expected HTTPS origin without path, credentials or query')
  return url.origin
}

function native (args, capture = false) {
  return execFileSync(client, ['plugin', ...args], { env, encoding: 'utf8', stdio: capture ? 'pipe' : 'inherit' })
}

function register (dir) {
  native(['marketplace', 'add', dir])
  try {
    native([client === 'codex' ? 'add' : 'install', id])
  } catch (err) {
    native(['marketplace', 'remove', 'labplus'])
    throw err
  }
}

function unregister () {
  native(client === 'codex' ? ['remove', id] : ['uninstall', '--keep-data', '--scope', 'user', id])
  try {
    native(['marketplace', 'remove', 'labplus'])
  } catch (err) {
    native([client === 'codex' ? 'add' : 'install', id])
    throw err
  }
}

function prepare (home, base) {
  const dir = mkdtempSync(join(home, version + '-'))
  for (const file of ['skills/labplus-development', 'cli', 'LICENSE', 'DEVICE_CORE_NOTICE.md', 'THIRD_PARTY_NOTICES.md']) {
    cpSync(join(pkg, file), join(dir, file), { recursive: true })
  }
  const meta = { name: 'labplus', version, description: 'Labplus MicroPython programming and device tools', author: { name: 'Labplus' }, license: 'Apache-2.0' }
  const mcp = type => ({ mcpServers: { 'labplus-knowledge': { type, url: base + '/mcp' } } })
  mkdirSync(join(dir, '.agents/plugins'), { recursive: true })
  mkdirSync(join(dir, '.claude-plugin'))
  // Codex requires a child directory as the marketplace plugin source.
  const codex = join(dir, 'plugins/labplus')
  mkdirSync(join(codex, '.codex-plugin'), { recursive: true })
  save(join(codex, '.codex-plugin/plugin.json'), { ...meta, skills: './skills/', mcpServers: './.mcp.json' })
  save(join(dir, 'plugin.json'), { ...meta, extensions: { 'com.openai': { requires_local_executor: true } } })
  save(join(dir, '.agents/plugins/marketplace.json'), {
    name: 'labplus', interface: { displayName: 'Labplus' },
    plugins: [{ name: 'labplus', source: { source: 'local', path: './plugins/labplus' }, category: 'Productivity', policy: { installation: 'AVAILABLE', authentication: 'ON_INSTALL' } }]
  })
  save(join(dir, '.claude-plugin/plugin.json'), meta)
  save(join(dir, '.claude-plugin/marketplace.json'), { name: 'labplus', owner: meta.author, plugins: [{ name: 'labplus', source: './', description: meta.description }] })
  save(join(dir, 'mcp.json'), mcp('streamable-http'))
  save(join(dir, '.mcp.json'), mcp('http'))
  save(join(dir, 'workbuddy.json'), mcp('streamableHttp'))
  const skill = join(dir, 'skills/labplus-development/SKILL.md')
  const quote = path => process.platform === 'win32' ? "'" + path.replaceAll("'", "''") + "'" : "'" + path.replaceAll("'", "'\\''") + "'"
  const launch = (process.platform === 'win32' ? '& ' : '') + quote(process.execPath) + ' ' + quote(join(dir, 'device.mjs'))
  writeFileSync(skill, '\n## Installed device tools\n\nFor authorized operations run \u0060' + launch + ' --help\u0060 first (PowerShell on Windows). The launcher selects the matching Labplus catalog. Use \u0060firmware check\u0060 before proposing an application update. Never switch to install mode.\n', { flag: 'a' })
  cpSync(join(dir, 'skills'), join(codex, 'skills'), { recursive: true })
  cpSync(join(dir, '.mcp.json'), join(codex, '.mcp.json'))
  writeFileSync(join(dir, 'device.mjs'), 'import { execFileSync } from "node:child_process"\n' +
    'execFileSync(process.execPath, [' + JSON.stringify(join(dir, 'bin/labplus.mjs')) +
    ', "device", "' + client + '", ...process.argv.slice(2)], {stdio:"inherit"})\n')
  cpSync(join(pkg, 'bin'), join(dir, 'bin'), { recursive: true })
  cpSync(join(pkg, 'package.json'), join(dir, 'package.json'))
  execFileSync(process.execPath, [join(dir, cli), '--help'])
  return { dir, base, version, runtime: process.execPath }
}

async function latest (current, timeout = 10000) {
  const response = await fetch(current.base + '/plugin/latest.json', { redirect: 'error', signal: AbortSignal.timeout(timeout) })
  if (!response.ok) fail('Update check HTTP ' + response.status)
  const info = await response.json()
  if (info.name !== '@labplus/plugin' || !/^\d+\.\d+\.\d+$/.test(info.version) ||
      info.file !== 'labplus-plugin-' + info.version + '.tgz' || !/^[0-9a-f]{64}$/.test(info.sha256) ||
      !Number.isSafeInteger(info.bytes) || info.bytes < 1 || info.bytes > 64 * 1024 * 1024) fail('Invalid plugin metadata')
  const old = current.version.split('.').map(Number)
  const diff = info.version.split('.').map((x, i) => Number(x) - old[i]).find(n => n !== 0)
  return { ...info, available: diff > 0, url: current.base + '/plugin/' + info.file }
}

async function main () {
  if (!command || command === '--help') return console.log(usage)
  if (command === '--version') return console.log(version)
  if (!clients.includes(client)) fail(usage)
  const home = resolve(process.env.LABPLUS_HOME || join(homedir(), '.labplus'), client)
  const path = join(home, 'active.json')
  const { current, previous } = existsSync(path) ? read(path) : {}
  if (command === 'version') return console.log({ installer: version, installed: current?.version, base: current?.base, dir: current?.dir })
  if (command !== 'install' && !current) fail('No managed installation for ' + client)
  if (command === 'device') {
    if (args[0] === 'firmware') {
      if (args.some(x => /^--(catalog|mode|image)(=|$)/.test(x))) fail('Use the configured application catalog')
      args.push('--catalog', current.base + '/firmware/catalog.json', '--mode', 'update')
    }
    const stamp = join(home, 'checked.json')
    if (!existsSync(stamp) || Date.now() - read(stamp) > 86400000) {
      try {
        save(stamp, Date.now())
        const info = await latest(current, 1200)
        if (info.available) console.error('Labplus ' + info.version + ' available. Run labplus update ' + client)
      } catch { /* Local device access works offline. */ }
    }
    return execFileSync(process.execPath, [join(current.dir, cli), ...args], { stdio: 'inherit' })
  }
  if (command === 'check-update' || command === 'update') {
    const info = await latest(current)
    console.log(info)
    if (!info.available || command === 'check-update') return
    const res = await fetch(info.url, { redirect: 'error', signal: AbortSignal.timeout(60000) })
    if (!res.ok) fail('Download HTTP ' + res.status)
    const chunks = []
    let size = 0
    for await (const chunk of res.body) {
      if ((size += chunk.length) > info.bytes) fail('Oversized package')
      chunks.push(chunk)
    }
    const bytes = Buffer.concat(chunks)
    if (size !== info.bytes || sha(bytes) !== info.sha256) fail('Package checksum mismatch')
    const stage = mkdtempSync(join(home, 'update-'))
    const file = join(stage, info.file)
    writeFileSync(file, bytes)
    const npm = ['install', '--offline', '--ignore-scripts', '--no-audit', '--no-fund', '--no-package-lock', '--prefix', '.', './' + info.file]
    const options = { cwd: stage, stdio: 'inherit' }
    const windows = process.platform === 'win32'
    if (windows) execFileSync(join(process.env.SystemRoot, 'System32/tar.exe'), ['-xzf', info.file], options)
    else if (process.env.npm_execpath?.endsWith('npm-cli.js')) execFileSync(process.execPath, [process.env.npm_execpath, ...npm], options)
    else execFileSync('npm', npm, options)
    const root = join(stage, windows ? 'package' : 'node_modules/@labplus/plugin')
    const meta = read(join(root, 'package.json'))
    if (meta.name !== info.name || meta.version !== info.version) fail('Package identity mismatch')
    return execFileSync(process.execPath, [join(root, 'bin/labplus.mjs'), 'install', client, '--base-url', current.base], { stdio: 'inherit' })
  }
  let next
  const manage = client === 'workbuddy' && (current?.workbuddy || (command === 'install' && args.includes('--configure-workbuddy')))
  if (command === 'install') {
    if (manage && args[2] === '--configure-workbuddy') args.splice(2, 1)
    if (args[0] !== '--base-url' || !args[1] || args.length > 3 || (args.length === 3 && args[2] !== '--dry-run')) fail(usage)
    const base = origin(args[1])
    if (args[2]) return console.log({ client, version, base, home })
    if (current && current.base !== base) fail('Uninstall before changing server')
    if (current?.version === version && !manage) return console.log('Already prepared', current.dir)
    mkdirSync(home, { recursive: true })
    next = current?.version === version && current.runtime === process.execPath ? { ...current } : prepare(home, base)
  } else if (command === 'rollback' && previous) next = previous
  else if (command !== 'uninstall') fail(usage)
  if (next && !existsSync(join(next.dir, cli))) fail('Missing installation')
  const temp = join(home, randomUUID() + '.json')
  const commit = () => {
    save(temp, next ? { current: next, previous: next.version === current?.version ? previous : current } : {})
    renameSync(temp, path)
  }
  if (client !== 'workbuddy') {
    const list = JSON.parse(native(['marketplace', 'list', '--json'], true))
    const entries = list.marketplaces ?? list
    if (!Array.isArray(entries)) fail('Unknown marketplace format')
    const existing = entries.find(m => m.name === 'labplus')
    if (current) {
      const source = existing?.root ?? existing?.source?.path
      if (!source || resolve(source) !== resolve(current.dir)) fail('Marketplace path changed externally')
      unregister()
    } else if (existing) fail('Existing unmanaged Labplus marketplace')
    let installed = false
    try {
      if (next) register(next.dir)
      installed = Boolean(next)
      commit()
    } catch (err) {
      if (installed) unregister()
      if (current) register(current.dir)
      throw err
    }
  } else if (manage) {
    configure(current, next, commit)
  } else {
    commit()
    console.log(next ? 'Import skills/labplus-development and workbuddy.json manually from' : 'Remove the imported Skill and MCP manually in WorkBuddy')
  }
  console.log(client, next?.version ?? 'unregistered', next?.dir ?? '')
}

main().catch(err => { console.error(err.message); process.exitCode = 1 })
