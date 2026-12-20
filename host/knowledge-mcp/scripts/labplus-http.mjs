// SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
// SPDX-License-Identifier: Apache-2.0
import { resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { createMcpExpressApp } from '@modelcontextprotocol/sdk/server/express.js'
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js'
import { labplusFactory, loadLabplus } from './labplus.mjs'

// Bind only to loopback. Reverse proxies must forward a loopback Host.
export function labplusHttp(packs) {
  const app = createMcpExpressApp({ host: '127.0.0.1' })
  // Validate the complete catalog before accepting connections.
  const createServer = labplusFactory(packs)
  app.post('/mcp', async (req, res) => {
    if (req.headers.origin !== undefined) return res.sendStatus(403)
    const server = createServer()
    const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: undefined })
    res.once('close', () => { void server.close() })
    try {
      await server.connect(transport)
      await transport.handleRequest(req, res, req.body)
    } catch {
      if (!res.headersSent) res.sendStatus(500)
      else res.end()
    }
  })
  app.all('/mcp', (_req, res) => res.set('Allow', 'POST').sendStatus(405))
  app.use((_err, _req, res, _next) => res.sendStatus(400))
  return app
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const port = Number(process.env.PORT ?? 8787)
  if (!Number.isInteger(port) || port < 1 || port > 65535) throw new Error('Invalid PORT')
  labplusHttp(loadLabplus(process.argv.slice(2))).listen(port, '127.0.0.1', () => {
    console.error(`Labplus MCP listening on http://127.0.0.1:${port}/mcp`)
  })
}
