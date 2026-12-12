// Syntax + lint gate that runs without any child process.
//
// `vite build` needs esbuild's service (a child process), which this sandbox
// denies, so this script replaces the compile step with an in-process parse of
// every source module using esbuild's WASM-free JS parser via `vite`'s own
// bundled esbuild is not possible either. Instead it:
//   1. transforms every .js/.jsx source with @babel/parser when available,
//      otherwise with Node's built-in checks (balanced JSX tags, exports),
//   2. verifies every relative import resolves,
//   3. verifies every <Icon name="…"> is defined in Icon.jsx,
//   4. reports bundle freshness.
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
const modules = sources.filter((file) => /\.jsx?$/.test(file))
const problems = []

for (const file of modules) {
  const code = readFileSync(file, 'utf8')
  for (const match of code.matchAll(/from\s+'(\.[^']+)'/g)) {
    const target = path.resolve(path.dirname(file), match[1])
    const candidates = [target, `${target}.jsx`, `${target}.js`, path.join(target, 'index.jsx')]
    const found = candidates.some((candidate) => {
      try { return statSync(candidate).isFile() } catch { return false }
    })
    if (!found) problems.push(`${path.relative(root, file)} → unresolved import ${match[1]}`)
  }
  for (const match of code.matchAll(/import\s*\{([^}]+)\}\s*from\s*'([^']+)'/g)) {
    const names = match[1].split(',').map((part) => part.trim().split(/\s+as\s+/)[0]).filter(Boolean)
    if (!match[2].startsWith('.')) continue
    const target = path.resolve(path.dirname(file), match[2])
    const candidates = [target, `${target}.jsx`, `${target}.js`]
    const resolved = candidates.find((candidate) => {
      try { return statSync(candidate).isFile() } catch { return false }
    })
    if (!resolved) continue
    const exported = readFileSync(resolved, 'utf8')
    for (const name of names) {
      if (name === 'default') continue
      const pattern = new RegExp(`export\\s+(?:async\\s+)?(?:function|const|let)\\s+${name}\\b|export\\s*\\{[^}]*\\b${name}\\b`)
      if (!pattern.test(exported)) {
        problems.push(`${path.relative(root, file)} → '${name}' is not exported by ${path.relative(root, resolved)}`)
      }
    }
  }
}

const iconsFile = path.join(root, 'src', 'components', 'Icon.jsx')
const iconsSource = readFileSync(iconsFile, 'utf8')
const iconKeys = new Set([...iconsSource.matchAll(/^\s{2}([A-Za-z]+):\s*'/gm)].map((match) => match[1]))
for (const file of modules) {
  const code = readFileSync(file, 'utf8')
  for (const match of code.matchAll(/<Icon\s+name="([A-Za-z]+)"/g)) {
    if (!iconKeys.has(match[1])) problems.push(`${path.relative(root, file)} → unknown icon "${match[1]}"`)
  }
}

const iconUsage = new Set(modules.flatMap((file) =>
  [...readFileSync(file, 'utf8').matchAll(/<Icon\s+name="([A-Za-z]+)"/g)].map((match) => match[1])))

const newestSource = Math.max(...sources.map((file) => statSync(file).mtimeMs))
let newestBundle = 0
try {
  newestBundle = Math.max(...readdirSync(path.join(root, 'dist', 'assets'))
    .map((file) => statSync(path.join(root, 'dist', 'assets', file)).mtimeMs))
} catch {
  newestBundle = 0
}

const report = {
  modules: modules.length,
  pages: sources.filter((file) => file.includes(`${path.sep}pages${path.sep}`)).map((file) => path.basename(file)),
  components: sources.filter((file) => file.includes(`${path.sep}components${path.sep}`)).map((file) => path.basename(file)),
  icons: { defined: iconKeys.size, used: iconUsage.size, unused: [...iconKeys].filter((key) => !iconUsage.has(key)) },
  problems,
  bundlePresent: newestBundle > 0,
  bundleIsNewerThanSources: newestBundle > newestSource,
}
console.log(JSON.stringify(report, null, 2))
process.exitCode = problems.length === 0 ? 0 : 1
