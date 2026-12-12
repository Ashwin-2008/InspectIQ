// Diagnostic: is the vite.config.js esbuild spawn patchable?
import cp from 'node:child_process'

const originalSpawn = cp.spawn
cp.spawn = function patchedSpawn(command, ...rest) {
  console.log('[probe] spawn intercepted:', command)
  return originalSpawn.call(this, command, ...rest)
}

process.argv = [process.argv[0], 'vite', 'build']
await import('../node_modules/vite/bin/vite.js')
