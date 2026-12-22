// SPDX-License-Identifier: Apache-2.0
// Run on the server in a new, inactive release directory. Preserve exact-version knowledge.
import { existsSync, copyFileSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { createHash } from 'node:crypto'

const old = resolve(process.argv[2])
const dest = resolve(process.argv[3])
if (old === dest) throw Error('Use a new release directory')
const json = path => JSON.parse(readFileSync(path, 'utf8'))
const folder = 'private/mcp'
const catalog = 'public/firmware/catalog.json'
const current = json(join(dest, catalog))
const release = current.releases[0]
const previous = json(join(old, catalog))
const active = join(dest, folder, 'labplus.json')
const knowledge = json(active)
if (release.board !== knowledge.boards[0].id || release.version !== knowledge.firmwareVersion || release.image.sha256 !== knowledge.boards[0].inventory.appSha256) {
  throw Error('Application and knowledge mismatch')
}
const published = current.releases.slice()
const known = new Set(readdirSync(join(dest, folder)).filter(n => /^(labplus|history-[0-9a-f]{64})\.json$/.test(n))
  .flatMap(n => {
    const pack = json(join(dest, folder, n))
    return pack.boards.map(b => JSON.stringify([pack.firmwareVersion, b.id, b.profile]))
  }))
for (const entry of previous.releases) {
  if (!/^LABPLUS_[A-Z0-9_]+$/.test(entry.board) || !/^[a-zA-Z0-9][a-zA-Z0-9._-]{0,30}$/.test(entry.version)) throw Error('Unexpected board or version')
  const same = published.find(item => item.board === entry.board && item.version === entry.version)
  if (same) {
    if (entry.image.sha256 !== same.image.sha256) throw Error('Change version before publishing different firmware')
    if (entry.image.url === same.image.url) continue
  }
  const path = join('public/firmware', entry.board, entry.version)
  const pathname = new URL(entry.image.url).pathname
  const name = pathname.split('/').pop()
  if (pathname !== '/firmware/' + entry.board + '/' + entry.version + '/' + name ||
      !/^[a-zA-Z0-9][a-zA-Z0-9._-]*\.bin$/.test(name)) throw Error('Unexpected firmware path')
  const file = join(path, name)
  const bytes = readFileSync(join(old, file))
  if (createHash('sha256').update(bytes).digest('hex') !== entry.image.sha256) throw Error('Previous image digest mismatch')
  mkdirSync(join(dest, path), { recursive: true })
  if (existsSync(join(dest, file))) {
    if (!bytes.equals(readFileSync(join(dest, file)))) throw Error('Conflicting firmware file')
  } else writeFileSync(join(dest, file), bytes, { flag: 'wx' })
  if (!same) current.releases.push(entry)
}
for (const name of readdirSync(join(old, folder))) {
  if (!/^(labplus|history-[0-9a-f]{64})\.json$/.test(name)) continue
  const file = join(old, folder, name)
  const snapshot = json(file)
  if (snapshot.boards.every(b => known.has(JSON.stringify([snapshot.firmwareVersion, b.id, b.profile])))) continue
  if (!/^[0-9a-f]{64}$/.test(snapshot.snapshotVersion)) throw Error('Invalid snapshot')
  copyFileSync(file, join(dest, folder, 'history-' + snapshot.snapshotVersion + '.json'))
}
for (const name of readdirSync(join(old, 'public/plugin'))) {
  if (!/^labplus-plugin-\d+\.\d+\.\d+\.tgz$/.test(name)) continue
  const path = join('public/plugin', name)
  const bytes = readFileSync(join(old, path))
  if (name === json(join(dest, 'public/plugin/latest.json')).file) {
    if (!bytes.equals(readFileSync(join(dest, path)))) throw Error('Change plugin version before publishing different content')
  } else writeFileSync(join(dest, path), bytes, { flag: 'wx' })
}
writeFileSync(join(dest, catalog), JSON.stringify(current, null, 2) + '\n')
