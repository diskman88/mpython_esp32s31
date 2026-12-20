// SPDX-License-Identifier: Apache-2.0
// Run on the server in a new, inactive release directory. Preserve exact-version knowledge.
import { copyFileSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs'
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
if (release.version !== knowledge.firmwareVersion || release.image.sha256 !== knowledge.boards[0].inventory.appSha256) {
  throw Error('Application and knowledge mismatch')
}
for (const entry of previous.releases) {
  if (entry.board !== release.board || !/^[a-zA-Z0-9][a-zA-Z0-9._-]{0,30}$/.test(entry.version)) throw Error('Unexpected board or version')
  if (entry.version === release.version) {
    if (entry.image.sha256 !== release.image.sha256) throw Error('Change version before publishing different firmware')
    continue
  }
  const path = join('public/firmware', entry.board, entry.version)
  const file = join(path, 'esp-vision.bin')
  const bytes = readFileSync(join(old, file))
  if (createHash('sha256').update(bytes).digest('hex') !== entry.image.sha256) throw Error('Previous image digest mismatch')
  mkdirSync(join(dest, path), { recursive: true })
  writeFileSync(join(dest, file), bytes, { flag: 'wx' })
  current.releases.push(entry)
}
for (const name of readdirSync(join(old, folder))) {
  if (!/^(labplus|history-[0-9a-f]{64})\.json$/.test(name)) continue
  const file = join(old, folder, name)
  const snapshot = json(file)
  if (knowledge.firmwareVersion === snapshot.firmwareVersion) continue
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
