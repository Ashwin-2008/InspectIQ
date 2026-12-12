import { useEffect, useRef, useState } from 'react'
import { inspectImage, inspectSample, runDemoInspection } from '../api'
import Icon from './Icon'
import InspectionViewer from './InspectionViewer'
import { Card, EmptyState, Spinner, StatusBadge, formatDate, ms, pct } from './ui'

export default function InspectionStudio({ models, activeId, onComplete, onModelChange }) {
  const [file, setFile] = useState(null)
  const [localImage, setLocalImage] = useState(null)
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [drag, setDrag] = useState(false)
  const [modelId, setModelId] = useState(activeId || '')
  const [threshold, setThreshold] = useState(0.25)
  const [product, setProduct] = useState('')
  const [batch, setBatch] = useState('')
  const [demoNotice, setDemoNotice] = useState('')
  const inputRef = useRef(null)

  useEffect(() => {
    if (!modelId && activeId) setModelId(activeId)
  }, [activeId, modelId])

  const current = models.find((model) => model.id === modelId)
  useEffect(() => {
    if (current?.confidence_threshold) setThreshold(current.confidence_threshold)
    if (current && onModelChange) onModelChange(current.id)
  }, [current?.id])

  function choose(next) {
    if (!next) return
    if (!next.type.startsWith('image/')) {
      setError('Choose a JPG, PNG or WebP surface image.')
      return
    }
    if (next.size > 8 * 1024 * 1024) {
      setError('Image exceeds the 8 MB inspection limit.')
      return
    }
    setFile(next)
    setLocalImage(URL.createObjectURL(next))
    setResult(null)
    setDemoNotice('')
    setError('')
  }

  async function run(useSample = false) {
    if (!modelId) return
    setBusy(true)
    setError('')
    setDemoNotice('')
    try {
      const inspection = useSample
        ? await inspectSample({ modelId, confidence: threshold })
        : await inspectImage(file, { modelId, confidence: threshold, product, productionBatch: batch })
      const payload = useSample ? inspection.inspection : inspection
      setResult(payload)
      if (useSample) setLocalImage(null)
      if (onComplete) onComplete(payload)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  async function runDemo() {
    if (!modelId) return
    setBusy(true)
    setError('')
    setDemoNotice('')
    try {
      const demo = await runDemoInspection({ modelId, confidence: threshold })
      setResult({
        decision: demo.decision,
        severity: demo.severity,
        reasons: demo.reasons,
        detections: demo.detections,
        model_name: demo.model_name,
        model_version: demo.model_version,
        confidence_threshold: demo.confidence,
        inference_ms: demo.inference_ms,
        annotated_url: demo.annotated_url,
        image_url: demo.image_url,
        demo: true,
      })
      setLocalImage(null)
      setDemoNotice(demo.notice)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="studio-grid">
      <Card className="studio-controls" title="Inspection setup" subtitle="Active model and decision gate">
        <div className="field">
          <label htmlFor="studio-model">Inspection model</label>
          <select id="studio-model" value={modelId} onChange={(event) => setModelId(event.target.value)}>
            {models.map((model) => (
              <option key={model.id} value={model.id}>{model.name} · v{model.version}</option>
            ))}
          </select>
          {current && (
            <div className="inline-meta">
              <span>{current.architecture}</span><span>{current.params_m}M params</span>
              <span>{current.onnx_size_mb?.toFixed(1)} MB ONNX</span>
            </div>
          )}
        </div>

        <div className="field">
          <div className="field-row"><label htmlFor="studio-threshold">Operating confidence</label><b className="mono">{threshold.toFixed(2)}</b></div>
          <input id="studio-threshold" className="range" type="range" min="0.05" max="0.75" step="0.01"
            value={threshold} onChange={(event) => setThreshold(Number(event.target.value))} />
          <div className="range-labels"><span>Higher recall</span><span>Higher precision</span></div>
        </div>

        <div className="field-grid">
          <div className="field">
            <label htmlFor="studio-product">Product</label>
            <input id="studio-product" value={product} onChange={(event) => setProduct(event.target.value)} placeholder="Optional" />
          </div>
          <div className="field">
            <label htmlFor="studio-batch">Production batch</label>
            <input id="studio-batch" value={batch} onChange={(event) => setBatch(event.target.value)} placeholder="Optional" />
          </div>
        </div>

        <div
          className={`upload-zone ${drag ? 'drag' : ''}`}
          onClick={() => inputRef.current?.click()}
          onDragOver={(event) => { event.preventDefault(); setDrag(true) }}
          onDragLeave={() => setDrag(false)}
          onDrop={(event) => {
            event.preventDefault()
            setDrag(false)
            choose(event.dataTransfer.files?.[0])
          }}
        >
          <input ref={inputRef} hidden type="file" accept="image/png,image/jpeg,image/webp" onChange={(event) => choose(event.target.files?.[0])} />
          {localImage ? (
            <>
              <img src={localImage} alt="Selected surface" />
              <button type="button" className="replace-file" onClick={(event) => { event.stopPropagation(); inputRef.current?.click() }}>Replace frame</button>
            </>
          ) : (
            <>
              <span className="upload-icon"><Icon name="upload" size={22} /></span>
              <strong>Drop a steel surface frame</strong>
              <span>JPG · PNG · WebP · max 8 MB</span>
            </>
          )}
        </div>

        <div className="studio-actions">
          <button type="button" className="btn primary" disabled={busy || !modelId || !file} onClick={() => run(false)}>
            {busy ? <Spinner label="Inspecting" /> : <><Icon name="scan" size={16} /> Run inspection</>}
          </button>
          <button type="button" className="btn secondary" disabled={busy || !modelId} onClick={() => run(true)}>
            <Icon name="play" size={14} /> Sample
          </button>
          <button type="button" className="btn ghost" disabled={busy || !modelId} onClick={runDemo} title="Renders a synthetic scene in memory and does not store an inspection">
            <Icon name="grid" size={14} /> Connectivity demo
          </button>
        </div>
        {error && <div className="alert error"><Icon name="alert" size={16} /> {error}</div>}
        {demoNotice && <div className="alert info"><Icon name="info" size={16} /> {demoNotice}</div>}
        <p className="form-note"><Icon name="shield" size={14} /> Decisions are advisory and remain subject to the human-review gate.</p>
      </Card>

      <Card className="studio-result" title="Inspection output" subtitle="Original and annotated evidence with model traceability"
        action={result ? <StatusBadge decision={result.decision} /> : null}>
        {!result && !localImage ? (
          <EmptyState icon="image" title="Awaiting a surface frame" message="The selected frame will be inspected by the active YOLO11 model and stored in inspection history." />
        ) : (
          <>
            <InspectionViewer inspection={result} localImage={localImage} />
            {result && result.demo && <div className="alert info"><Icon name="info" size={16} /> Synthetic demo output — excluded from history and analytics.</div>}
            {result && (
              <div className="result-summary">
                <div className="result-metric"><span>Decision</span><strong className={`decision-text ${result.decision.toLowerCase()}`}>{result.decision.replace('_', ' ')}</strong></div>
                <div className="result-metric"><span>Defects</span><strong>{result.detections?.length || 0}</strong></div>
                <div className="result-metric"><span>Inference</span><strong>{ms(result.inference_ms)}</strong></div>
                <div className="result-metric"><span>Severity</span><strong>{result.severity || '—'}</strong></div>
                <div className="result-metric"><span>Model</span><strong>{result.model_name} <small>v{result.model_version}</small></strong></div>
                <div className="result-metric"><span>Confidence gate</span><strong>{result.confidence_threshold?.toFixed(3)}</strong></div>
              </div>
            )}
            {result && (
              <div className="result-reasons">
                {(result.reasons || []).map((reason) => <span key={reason}><Icon name="alert" size={12} /> {reason}</span>)}
              </div>
            )}
          </>
        )}
      </Card>
    </div>
  )
}
