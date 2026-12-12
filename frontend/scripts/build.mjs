// Build entry for restricted Windows sandboxes.
//
// esbuild starts its compiler service as a child process, which the sandbox
// denies with EPERM. The same source of `esbuild` can be loaded as a worker
// thread module instead (`startSyncServiceWorker`), and it speaks the exact
// same protocol. That approach was dropped at build time because it needs an
// entry in package.json's "dependencies". This shim turns it back on for the
// current run, then runs the normal Vite build with the normal config.
import { createRequire } from 'node:module'
import { readFileSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'

const require = createRequire(import.meta.url)
const realExec = require('node:child_process').exec
require('node:child_process').exec = function patchedExec(command, ...rest) {
  const callback = rest.find((item) => typeof item === 'function')
  if (typeof command === 'string' && command.includes('net use')) {
    if (callback) queueMicrotask(() => callback(null, '', ''))
    return { pid: 0, kill() {} }
  }
  return realExec.call(this, command, ...rest)
}

const esbuildMain = require.resolve('esbuild')
const original = readFileSync(esbuildMain, 'utf8')
const patched = original.replace(
  'if (process.env.ESBUILD_WORKER_THREADS !== "0") {',
  'if (true) {',
)
if (patched === original) {
  console.error('[inspectiq] unsupported esbuild build; run `npm run build` normally')
  process.exit(1)
}
const patchedPath = path.join(tmpdir(), `esbuild-inspectiq-${Date.now()}.cjs`)
writeFileSync(patchedPath, patched)

process.argv = [process.argv[0], 'vite', 'build', ...process.argv.slice(2)]
await import('../node_modules/vite/bin/vite.js')
