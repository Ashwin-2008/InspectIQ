// Vite replaces import.meta.env at build time. The guarded read keeps the module
// usable in a plain script context (no bundler) instead of throwing on startup.
const env = (typeof import.meta !== 'undefined' && import.meta.env) || {}
const base = env.VITE_API_BASE || '/api'

async function json(response) {
  const body = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(body.detail || `Request failed (${response.status})`)
  return body
}

function query(params = {}) {
  const search = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') search.set(key, value)
  })
  const text = search.toString()
  return text ? `?${text}` : ''
}

export async function getHealth() {
  return json(await fetch(`${base}/health`))
}

export async function getCapabilities() {
  return json(await fetch(`${base}/capabilities`))
}

export async function getModels() {
  return json(await fetch(`${base}/models`))
}

export async function getActiveModel() {
  return json(await fetch(`${base}/models/active`))
}

export async function activateModel(modelId) {
  return json(await fetch(`${base}/models/${modelId}/activate`, { method: 'POST' }))
}

export async function measureBenchmark(modelId, runs = 5) {
  return json(await fetch(`${base}/benchmark${query({ model_id: modelId, runs })}`))
}

export async function runDemoInspection(options = {}) {
  const form = new FormData()
  if (options.modelId) form.append('model_id', options.modelId)
  if (options.confidence !== undefined) form.append('confidence', String(options.confidence))
  return json(await fetch(`${base}/demo/inspection`, { method: 'POST', body: form }))
}

export async function getModel(modelId) {
  return json(await fetch(`${base}/models/${modelId}`))
}

export async function inspectImage(file, options = {}) {
  const form = new FormData()
  form.append('file', file)
  if (options.modelId) form.append('model_id', options.modelId)
  if (options.confidence !== undefined) form.append('confidence', String(options.confidence))
  form.append('industry', options.industry || 'Steel manufacturing')
  if (options.product) form.append('product', options.product)
  if (options.productionBatch) form.append('production_batch', options.productionBatch)
  if (options.inspectionProfile) form.append('inspection_profile', options.inspectionProfile)
  return json(await fetch(`${base}/inspections/image`, { method: 'POST', body: form }))
}

export async function inspectSample(options = {}) {
  const form = new FormData()
  if (options.modelId) form.append('model_id', options.modelId)
  if (options.confidence !== undefined) form.append('confidence', String(options.confidence))
  return json(await fetch(`${base}/inspections/sample`, { method: 'POST', body: form }))
}

export async function inspectVideo(file, options = {}) {
  const form = new FormData()
  form.append('file', file)
  if (options.modelId) form.append('model_id', options.modelId)
  if (options.confidence !== undefined) form.append('confidence', String(options.confidence))
  form.append('sample_fps', String(options.sampleFps ?? 1))
  form.append('max_frames', String(options.maxFrames ?? 36))
  if (options.product) form.append('product', options.product)
  if (options.productionBatch) form.append('production_batch', options.productionBatch)
  return json(await fetch(`${base}/inspections/video`, { method: 'POST', body: form }))
}

export async function getInspections(filters = {}) {
  return json(await fetch(`${base}/inspections${query(filters)}`))
}

export async function getInspection(id) {
  return json(await fetch(`${base}/inspections/${id}`))
}

export async function reviewInspection(id, payload) {
  const form = new FormData()
  form.append('decision', payload.decision)
  form.append('reviewer', payload.reviewer || 'Quality reviewer')
  form.append('notes', payload.notes || '')
  return json(await fetch(`${base}/inspections/${id}/review`, { method: 'PATCH', body: form }))
}

export async function getSummary() {
  return json(await fetch(`${base}/analytics/summary`))
}

export async function getDefectAnalytics() {
  return json(await fetch(`${base}/analytics/defects`))
}

export async function getPerformance() {
  return json(await fetch(`${base}/analytics/performance`))
}
