import { ComparisonBars } from '../components/Charts'
import Icon from '../components/Icon'
import { Card, PageHeader, ProgressBar, pct } from '../components/ui'

export default function ModelPerformance({ models, activeId, navigate }) {
  const active = models.find((model) => model.id === activeId) || models[0]
  const perClass = active?.metrics?.per_class || {}

  return (
    <div className="page">
      <PageHeader
        title="Model Performance"
        subtitle="Measured validation and held-out test results. No synthetic scores are displayed."
        actions={<button type="button" className="btn secondary" onClick={() => navigate('model-registry')}><Icon name="model" size={16} /> Model registry</button>}
      />

      {active ? (
        <>
          <div className="perf-hero">
            <div className="perf-identity">
              <span className="model-orb large"><Icon name="performance" size={25} /></span>
              <div>
                <span className="eyebrow">ACTIVE MODEL</span>
                <h2>{active.name}</h2>
                <p>v{active.version} · {active.architecture} · {active.params_m}M params · {active.onnx_size_mb?.toFixed(2)} MB ONNX</p>
              </div>
            </div>
            <div className="perf-scores">
              <div><span>Precision</span><strong>{pct(active.metrics?.precision)}</strong></div>
              <div><span>Recall</span><strong>{pct(active.metrics?.recall)}</strong></div>
              <div><span>F1</span><strong>{pct(active.metrics?.f1)}</strong></div>
              <div><span>mAP50</span><strong>{pct(active.metrics?.map50)}</strong></div>
              <div><span>mAP50-95</span><strong>{pct(active.metrics?.map50_95)}</strong></div>
            </div>
          </div>

          <div className="two-col">
            <Card title="Per-class test performance" subtitle="Precision, recall and F1 from the stored evaluation">
              <div className="class-metrics">
                {Object.entries(perClass).map(([name, metrics]) => (
                  <div key={name} className="class-metric">
                    <div className="class-metric-head"><strong>{name.replace(/_/g, ' ')}</strong><span>{metrics.tp} TP · {metrics.fp} FP · {metrics.fn} FN</span></div>
                    <div className="bar-row"><span>Precision</span><ProgressBar value={metrics.precision} /><b>{pct(metrics.precision)}</b></div>
                    <div className="bar-row"><span>Recall</span><ProgressBar value={metrics.recall} tone="green" /><b>{pct(metrics.recall)}</b></div>
                    <div className="bar-row"><span>F1</span><ProgressBar value={metrics.f1} tone="amber" /><b>{pct(metrics.f1)}</b></div>
                  </div>
                ))}
              </div>
            </Card>

            <Card title="Runtime and validation" subtitle="Calibration and measured CPU latency">
              <div className="perf-facts">
                <div><span>Operating confidence</span><b>{active.confidence_threshold}</b></div>
                <div><span>Validation precision</span><b>{pct(active.validation?.precision)}</b></div>
                <div><span>Validation recall</span><b>{pct(active.validation?.recall)}</b></div>
                <div><span>Validation F2</span><b>{pct(active.validation?.f2)}</b></div>
                <div><span>ONNX file size</span><b>{active.onnx_size_mb?.toFixed(2)} MB</b></div>
                <div><span>Checkpoint size</span><b>{active.checkpoint_size_mb?.toFixed(2)} MB</b></div>
                <div><span>Latency p50</span><b>{active.latency?.p50_ms ? `${active.latency.p50_ms.toFixed(1)} ms` : 'not benchmarked'}</b></div>
                <div><span>Latency p95</span><b>{active.latency?.p95_ms ? `${active.latency.p95_ms.toFixed(1)} ms` : 'not benchmarked'}</b></div>
                <div><span>Throughput</span><b>{active.latency?.fps ? `${active.latency.fps.toFixed(1)} FPS` : '—'}</b></div>
                <div><span>Test images</span><b>{active.metrics?.image_count || '—'}</b></div>
              </div>
              <div className="registry-trace">
                <span className="mono">CHECKPOINT</span><code>{active.checkpoint_path}</code>
                <span className="mono">ONNX</span><code>{active.onnx_path}</code>
                <span className="mono">CHECKPOINT SHA-256</span><code>{active.sha256 || '—'}</code>
                <span className="mono">ONNX SHA-256</span><code>{active.onnx_sha256 || '—'}</code>
              </div>
            </Card>
          </div>

          <Card title="Compare registered models" subtitle="Test metrics across Nano / Small / Medium">
            <ComparisonBars models={models} height={300} />
          </Card>
        </>
      ) : (
        <Card><p className="muted-text">No models registered.</p></Card>
      )}
    </div>
  )
}
