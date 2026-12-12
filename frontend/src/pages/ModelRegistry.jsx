import { useState } from 'react'
import { activateModel, measureBenchmark } from '../api'
import { ComparisonBars } from '../components/Charts'
import Icon from '../components/Icon'
import { Card, PageHeader, pct, ms } from '../components/ui'

export default function ModelRegistry({ models, activeId, refreshModels, navigate, service }) {
  const [busy, setBusy] = useState('')
  const [measuring, setMeasuring] = useState('')
  const [error, setError] = useState('')
  const champion = models.find((model) => model.is_champion)

  async function activate(model) {
    setBusy(model.id)
    setError('')
    try {
      await activateModel(model.id)
      await refreshModels()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy('')
    }
  }

  async function measure(model) {
    setMeasuring(model.id)
    setError('')
    try {
      await measureBenchmark(model.id, 5)
      await refreshModels()
    } catch (err) {
      setError(err.message)
    } finally {
      setMeasuring('')
    }
  }

  return (
    <div className="page">
      <PageHeader
        title="Model Registry"
        subtitle="Registered YOLO11 checkpoints, evaluation evidence and the active inspection model."
        actions={<span className="registry-count"><Icon name="database" size={15} /> {models.length} registered</span>}
      />

      {error && <div className="alert error"><Icon name="alert" size={16} /> {error}</div>}

      <div className="registry-banner">
        <span className="banner-icon"><Icon name="model" size={22} /></span>
        <div>
          <strong>Provisional champion · {champion?.name || 'Not configured'}</strong>
          <p>Champion is selected from held-out evaluation evidence. The administrator may activate any available checkpoint; every inspection records the exact model version used.</p>
        </div>
        <span className="mono">ONNX · CPU</span>
      </div>

      <div className="model-card-grid">
        {models.map((model) => (
          <article key={model.id} className={`model-card ${model.is_active ? 'selected' : ''}`}>
            <div className="model-card-head">
              <span className="model-badge">{model.architecture}</span>
              {model.is_active && <span className="active-dot">Active</span>}
              {model.is_champion && <span className="champion-pill">Champion</span>}
            </div>
            <h2>{model.name}</h2>
            <p className="model-meta-line">v{model.version} · {model.params_m}M params · {(model.onnx_size_mb || 0).toFixed(1)} MB ONNX</p>
            <div className="model-stat-row">
              <div><span>Precision</span><b>{pct(model.metrics?.precision)}</b></div>
              <div><span>Recall</span><b>{pct(model.metrics?.recall)}</b></div>
              <div><span>F1</span><b>{pct(model.metrics?.f1)}</b></div>
            </div>
            <div className="model-stat-row muted">
              <div><span>mAP50</span><b>{pct(model.metrics?.map50)}</b></div>
              <div><span>mAP50-95</span><b>{pct(model.metrics?.map50_95)}</b></div>
              <div><span>Gate</span><b>{model.confidence_threshold}</b></div>
            </div>
            <div className="model-card-foot">
              <span className="file-chip"><Icon name="rows" size={13} /> {(model.checkpoint_size_mb || 0).toFixed(1)} MB .pt</span>
              <span className="file-chip"><Icon name="model" size={13} /> {(model.onnx_size_mb || 0).toFixed(1)} MB .onnx</span>
            </div>
            <div className="model-card-foot">
              <span className="file-chip"><Icon name="timer" size={13} /> {model.latency?.p50_ms ? `p50 ${ms(model.latency.p50_ms)}` : 'latency not measured'}</span>
            </div>
            <div className="model-card-actions">
              <button type="button" className="btn secondary small" onClick={() => navigate('model-performance')}>Details</button>
              <button type="button" className="btn ghost small" disabled={measuring === model.id || !model.available} onClick={() => measure(model)}>
                {measuring === model.id ? 'Measuring…' : 'Benchmark'}
              </button>
              <button type="button" className="btn primary small" disabled={model.is_active || busy === model.id || !model.available} onClick={() => activate(model)}>
                {busy === model.id ? 'Activating…' : model.is_active ? 'In use' : 'Activate'}
              </button>
            </div>
          </article>
        ))}
      </div>

      <Card title="Model comparison" subtitle="Latest held-out test metrics stored with each checkpoint">
        <ComparisonBars models={models} height={280} />
      </Card>

      <Card title="Registry table" subtitle="Traceable artifacts and evaluation sources" flush>
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>Model</th><th>Version</th><th>Precision</th><th>Recall</th><th>F1</th><th>mAP50</th><th>mAP50-95</th><th>Gate</th><th>Latency p50</th><th>ONNX</th><th>Status</th></tr>
            </thead>
            <tbody>
              {models.map((model) => (
                <tr key={model.id}>
                  <td><strong>{model.name}</strong><small>{model.architecture}</small></td>
                  <td className="mono">{model.version}</td>
                  <td>{pct(model.metrics?.precision)}</td>
                  <td>{pct(model.metrics?.recall)}</td>
                  <td>{pct(model.metrics?.f1)}</td>
                  <td>{pct(model.metrics?.map50)}</td>
                  <td>{pct(model.metrics?.map50_95)}</td>
                  <td className="mono">{model.confidence_threshold}</td>
                  <td>{model.latency?.p50_ms ? ms(model.latency.p50_ms) : <span className="muted-text">—</span>}<small className="mono">{model.latency?.p95_ms ? `p95 ${ms(model.latency.p95_ms)}` : ''}</small></td>
                  <td>{model.onnx_size_mb?.toFixed(1)} MB<small className="mono">{model.onnx_sha256?.slice(0, 12)}</small></td>
                  <td>{model.is_active ? <span className="active-dot">Active</span> : <span className="muted-text">Standby</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
