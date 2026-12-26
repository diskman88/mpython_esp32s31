// SPDX-License-Identifier: Apache-2.0
// Exercise the staged HTTP bundle and the catalog actually shipped with it.
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFileSync, readdirSync } from 'node:fs'
import { resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import { once } from 'node:events'
import { Client } from '@modelcontextprotocol/sdk/client/index.js'
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js'

const root = resolve(process.argv[2])
const backend = resolve(root, 'private/mcp')
const { loadLabplus } = await import(pathToFileURL(resolve(backend, 'labplus.mjs')))
const { labplusHttp } = await import(pathToFileURL(resolve(backend, 'labplus-http.mjs')))
const packs = loadLabplus(readdirSync(backend).filter(n => n.endsWith('.json')).map(n => resolve(backend, n)))
const server = labplusHttp(packs).listen(0, '127.0.0.1')
const client = new Client({ name: 'release-check', version: '1' })
const read = file => JSON.parse(readFileSync(resolve(root, 'public', file)))
function verify(item) {
  const path = new URL(item.url).pathname
  const bytes = readFileSync(resolve(root, 'public', path.slice(1)))
  assert.equal(bytes.length, item.bytes)
  assert.equal(createHash('sha256').update(bytes).digest('hex'), item.sha256)
}
async function get(name, args, reject = false) {
  const reply = await client.callTool({ name, arguments: args })
  assert.equal(Boolean(reply.isError), reject, name)
  return JSON.parse(reply.content[0].text).result
}
try {
  await once(server, 'listening')
  await client.connect(new StreamableHTTPClientTransport(new URL('http://127.0.0.1:' + server.address().port + '/mcp')))
  for (const asset of read('assets/catalog.json').assets) if (asset.source === 'server') verify(asset)
  for (const { board, version, image } of read('firmware/catalog.json').releases) {
    verify(image)
    const prefix = ({LABPLUS_MPYTHON_V3_S3:'labplus_mpython_v3', LABPLUS_LEDONG_V2_S3:'labplus_ledong_v2'})[board] || board.toLowerCase()
    assert.ok(new URL(image.url).pathname.split('/').pop().startsWith(prefix + '-' + version + '-'))
    const select = { board, firmwareVersion: version, appSha256: image.sha256 }
    const product = await get('get_board', select)
    assert.equal(product.assetTool, 'list_assets')
    for (const category of ['music', 'speech']) assert.equal((await get('list_assets', { ...select, category })).length, 2)
    const ai = await get('list_assets', { ...select, category: 'ai' })
    assert.ok(ai.some(a => a.id === 'sine'))
    assert.equal(ai.some(a => a.category.startsWith('ai/face/')), product.capabilities.includes('ai.face_recognition'))
    await get('list_assets', { ...select, appSha256: '0'.repeat(64) }, true)
    await get('get_board', { ...select, target: product.target === 'esp32s3' ? 'esp32s31' : 'esp32s3' }, true)
    console.log(board, version, 'HTTP, firmware and assets verified')
  }
} finally {
  await client.close()
  server.close()
  server.closeAllConnections()
}
