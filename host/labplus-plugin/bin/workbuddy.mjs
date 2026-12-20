// SPDX-License-Identifier: Apache-2.0
import { createHash } from 'node:crypto'
import { cpSync, existsSync, lstatSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, renameSync, writeFileSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { homedir } from 'node:os'
import { isDeepStrictEqual } from 'node:util'

const name = 'labplus-knowledge'
const key = 'skills/labplus-development'
const server = base => ({ type: 'streamableHttp', url: base + '/mcp' })
const object = value => value && typeof value === 'object' && !Array.isArray(value)

function fingerprint (path) {
  const hash = createHash('sha256')
  function add (file) {
    const info = lstatSync(file)
    if (info.isDirectory()) {
      const entries = readdirSync(file).sort()
      hash.update(JSON.stringify(entries))
      for (const child of entries) add(join(file, child))
    } else if (info.isFile()) {
      hash.update('file:' + info.size + ':')
      hash.update(readFileSync(file))
    } else throw Error('Unexpected link or special file: ' + file)
  }
  add(path)
  return hash.digest('hex')
}

// Only manage a Skill and MCP explicitly registered by this installer.
// Never write trust flags, account databases or unrelated connector entries.
export function configure (current, next, commit) {
  const root = resolve(process.env.LABPLUS_WORKBUDDY_HOME || join(homedir(), '.workbuddy'))
  if (!existsSync(root) || !lstatSync(root).isDirectory()) throw Error('Start WorkBuddy once and exit it before setup')
  if (current && current.workbuddy?.root !== root) throw Error('Different WorkBuddy profile or manual installation. Check the previous installation first.')
  const skill = join(root, key)
  const config = join(root, 'mcp.json')
  if (existsSync(join(root, 'skills')) && !lstatSync(join(root, 'skills')).isDirectory()) throw Error('Unexpected WorkBuddy skills path')
  const oldSkill = existsSync(skill)
  if (oldSkill && (!current || fingerprint(skill) !== current.workbuddy.hash)) {
    throw Error('Existing or modified labplus-development Skill. Preserve it and resolve the conflict in WorkBuddy first.')
  }
  if (existsSync(config) && !lstatSync(config).isFile()) throw Error('Unexpected WorkBuddy MCP path')
  const before = existsSync(config) ? readFileSync(config, 'utf8') : null
  const data = before === null ? {} : JSON.parse(before.replace(/^\uFEFF/, ''))
  if (!object(data) || ('mcpServers' in data && !object(data.mcpServers))) throw Error('Invalid WorkBuddy mcp.json')
  const servers = data.mcpServers ??= {}
  if (name in servers && (!current || !isDeepStrictEqual(servers[name], server(current.base)))) {
    throw Error('Existing or modified labplus-knowledge connector. Resolve the conflict in WorkBuddy first.')
  }
  if (next && next.dir === current?.dir && oldSkill && name in servers) {
    console.log('WorkBuddy Skill and MCP already configured:', next.dir)
    return
  }
  if (next) servers[name] = server(next.base)
  else delete servers[name]

  const backup = join(root, 'labplus-backups')
  mkdirSync(backup, { recursive: true, mode: 0o700 })
  const stage = mkdtempSync(join(backup, 'switch-'))
  const temp = join(stage, 'next.json')
  const saved = join(stage, 'mcp.json')
  const previous = join(stage, 'previous')
  if (before !== null) writeFileSync(saved, before, { mode: 0o600 })
  const after = JSON.stringify(data, null, 2) + '\n'
  writeFileSync(temp, after, { mode: 0o600 })
  if (next) {
    cpSync(join(next.dir, key), join(stage, 'skill'), { recursive: true })
    next.workbuddy = { root, hash: fingerprint(join(stage, 'skill')) }
    mkdirSync(join(root, 'skills'), { recursive: true })
  }
  let moved = false
  let applied = false
  let written = false
  try {
    if ((existsSync(config) ? readFileSync(config, 'utf8') : null) !== before) throw Error('WorkBuddy configuration changed during setup')
    if (oldSkill) {
      renameSync(skill, previous)
      moved = true
    }
    if (next) {
      renameSync(join(stage, 'skill'), skill)
      applied = true
    }
    renameSync(temp, config)
    written = true
    if (next && (fingerprint(skill) !== next.workbuddy.hash ||
      !isDeepStrictEqual(JSON.parse(readFileSync(config, 'utf8')).mcpServers[name], server(next.base)))) {
      throw Error('WorkBuddy file verification failed')
    }
    commit()
  } catch (err) {
    if (written && readFileSync(config, 'utf8') === after) {
      if (before === null) renameSync(config, temp)
      else renameSync(saved, config)
    }
    if (applied) renameSync(skill, join(stage, 'skill'))
    if (moved) renameSync(previous, skill)
    throw err
  }
  console.log('WorkBuddy configuration backup:', stage)
  console.log(next ? 'Files verified. Restart WorkBuddy and review the labplus-knowledge trust request.' : 'WorkBuddy configuration removed. Restart WorkBuddy.')
}
