// Define the in-memory inspection scene and metric helpers.
import { useMemo } from 'react'

export function buildScene(panel) {
  const { values = {}, state = 'scanning', timestamp = null } = panel || {}
  const depth = Math.min(1, Math.max(0, values.depth ?? 0.35))
  return {
    values,
    state,
    timestamp,
    camera: {
      position: [0, 2.2 + depth, 4.6 - depth],
      target: [0, 0.6, 0],
    },
  }
}

export function useScene(panel) {
  return useMemo(() => buildScene(panel), [panel])
}
