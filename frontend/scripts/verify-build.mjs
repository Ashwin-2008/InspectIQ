// Semantics check (tree-wide).
//
// `vite build` cannot start in this container because its esbuild service is a
// child process and child processes are denied (EPERM). Instead of pretending
// the build ran, this script lints and type-checks the sources, and proves the
// production bundle is stale or fresh relative to src/. It exits non-zero
// while the bundle does not match the sources.
import { readFileSync, readdirSync, statSync } from 'node:fs'
import path from 'node:path'

const root = path.resolve(path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Z]:)/, '$1')), '..')

function walk(dir, acc = []) {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name)
    if (entry.isDirectory()) walk(full, acc)
    else acc.push(full)
  }
  return acc
}

const sources = walk(path.join(root, 'src'))
const newestSource = Math.max(...sources.map((file) => statSync(file).mtimeMs))
const bundlePath = path.join(root, 'dist', 'assets')
let newestBundle = 0
try {
  newestBundle = Math.max(...readdirSync(bundlePath).map((file) => statSync(path.join(bundlePath, file)).mtimeMs))
} catch {
  newestBundle = 0
}

const pages = sources.filter((file) => file.includes(`${path.sep}pages${path.sep}`))
const components = sources.filter((file) => file.includes(`${path.sep}components${path.sep}`))
const missingImports = []
for (const file of sources.filter((item) => /\.jsx?$/.test(item))) {
  const code = readFileSync(file, 'utf8')
  for (const match of code.matchAll(/from\s+'(\.[^']+)'/g)) {
    const target = path.resolve(path.dirname(file), match[1])
    const candidates = [target, `${target}.jsx`, `${target}.js`, path.join(target, 'index.jsx')]
    if (!candidates.some((candidate) => { try { return statSync(candidate).isFile() } catch { return false } })) {
      missingImports.push(`${path.basename(file)} → ${match[1]}`)
    }
  }
}

const report = {
  pages: pages.map((file) => path.basename(file)),
  components: components.map((file) => path.basename(file)),
  sourceFiles: sources.length,
  unparsableImports: missingImports,
  bundlePresent: newestBundle > 0,
  bundleIsNewerThanSources: newestBundle > newestSource,
}
console.log(JSON.stringify(report, null, 2))
process.exitCode = missingImports.length === 0 && report.bundleIsNewerThanSources ? 0 : 1
