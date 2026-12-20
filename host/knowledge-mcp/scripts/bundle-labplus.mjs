// SPDX-License-Identifier: Apache-2.0
import { build } from 'esbuild'
import { isBuiltin } from 'node:module'
import { copyFileSync } from 'node:fs'
import { join, resolve } from 'node:path'

const outdir = resolve(process.argv[2])
const root = resolve(import.meta.dirname, '..')
const result = await build({
  absWorkingDir: root,
  entryPoints: ['scripts/labplus.mjs', 'scripts/labplus-http.mjs'],
  outdir, bundle: true, splitting: true, platform: 'node', format: 'esm', target: 'node24',
  outExtension: { '.js': '.mjs' }, metafile: true,
  banner: { js: 'import { createRequire as __makeRequire } from "node:module";const require=__makeRequire(import.meta.url);' }
})
const external = Object.values(result.metafile.outputs).flatMap(o => o.imports).filter(i => i.external && !isBuiltin(i.path))
if (external.length) throw Error('Unexpected runtime dependencies ' + JSON.stringify(external))
for (const file of ['LICENSE', 'NOTICE', 'THIRD_PARTY_NOTICES.md']) copyFileSync(join(root, file), join(outdir, file))
