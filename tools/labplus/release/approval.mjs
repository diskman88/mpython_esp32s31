// SPDX-FileCopyrightText: 2026 Labplus
// SPDX-License-Identifier: Apache-2.0
// A review receipt binds decisions to content. The operator controls deployment.
import { createHash } from 'node:crypto'
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'

const [root, file, staging] = process.argv.slice(2)
const read = name => JSON.parse(readFileSync(name, 'utf8'))
const decision = read(file)
const sha = createHash('sha256').update(readFileSync(join(root, 'SHA256SUMS'))).digest('hex')
if (decision.schemaVersion !== 1 || decision.releaseId !== sha || decision.decision !== 'approved' ||
    (staging && readFileSync(staging, 'utf8').trim() !== sha)) {
  throw Error('Expected the same reviewed and staged release')
}
const dir = join(root, 'private/mcp')
const expected = {}
for (const path of readdirSync(dir).filter(f => f.endsWith('.json'))) {
  const pack = read(join(dir, path))
  for (const board of pack.boards) {
    const key = board.id + '/' + board.profile
    if (board.capabilityBasis !== 'build' || expected[key] || !board.inventory?.appSha256) throw Error('Invalid release board')
    const result = decision.boards[key]
    const ids = board.examples.map(e => e.id).sort()
    if (!result || result.snapshot !== pack.snapshotVersion || !Array.isArray(result.approved) ||
        JSON.stringify(result.approved.slice().sort()) !== JSON.stringify(ids)) throw Error('Incomplete review for ' + key)
    expected[key] = true
  }
}
if (!Object.keys(expected).length || Object.keys(expected).length !== Object.keys(decision.boards).length) {
  throw Error('Board set mismatch')
}
console.log('Review matches', sha)
