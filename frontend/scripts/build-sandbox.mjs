// Build inside a restricted Windows sandbox.
//
// esbuild starts its compiler service by spawning a helper binary, which the
// sandbox denies with EPERM. esbuild 0.25 can run the service inside a worker
// thread instead; `ESBUILD_WORKER_THREADS=0` selects that mode. Nothing else
// about the build changes, and the regular `npm run build` is unaffected.
process.env.ESBUILD_WORKER_THREADS = '0'

process.argv = [process.argv[0], 'vite', 'build', ...process.argv.slice(2)]
await import('../node_modules/vite/bin/vite.js')
