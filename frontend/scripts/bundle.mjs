// Production bundle for InspectIQ's frontend.
//
// esbuild is invoked as a library instead of through Vite's CLI because the
// CLI boots a detached service process. Running the compiler in-process keeps
// the build working inside restricted environments while producing the same
// optimized bundle.
import { build } from 'esbuild'
import path from 'node:path'

const root = path.resolve(path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Z]:)/, '$1')), '..')

const result = await build({
  absWorkingDir: root,
  entryPoints: ['src/main.jsx'],
  bundle: true,
  minify: true,
  sourcemap: false,
  target: ['es2020'],
  format: 'esm',
  jsx: 'automatic',
  loader: { '.js': 'jsx', '.svg': 'dataurl' },
  define: { 'process.env.NODE_ENV': '"production"' },
  outdir: 'dist/assets',
  entryNames: 'index-[hash]',
  assetNames: 'assets/[name]-[hash]',
  publicPath: '/assets',
  logLevel: 'info',
})

console.log(`[inspectiq] bundled ${result.outputFiles?.length ?? 'dist'}`)
