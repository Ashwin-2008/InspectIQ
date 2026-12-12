import { useEffect, useState } from 'react'
import { getDefectAnalytics, getInspections, getSummary } from '../api'
import { DecisionDonut, DefectBarChart, TimelineChart } from '../components/Charts'
import Icon from '../components/Icon'
import InspectionViewer from '../components/InspectionViewer'
import { Card, EmptyState, PageHeader, SeverityPill, StatusBadge, formatDate, ms, pct } from '../components/ui'

function KpiCard({ label, value, delta, tone, icon }) {
  return (
    <div className={`kpi-card ${tone || ''}`}>
      <div className="kpi-top"><span>{label}</span><i className="kpi-icon"><Icon name={icon} size={15} /></i></div>
      <strong>{value}</strong>
      {delta && <small>{delta}</small>}
    </div>
  )
}

export default function Dashboard({ models, activeId, navigate, summary, refreshSummary, capabilities }) {
  const [defects, setDefects] = useState(null)
  const [latest, setLatest] = useState([])
  const [error, setError] = useState('')
  const active = models.find((model) => model.id === activeId)

  useEffect(() => {
    Promise.all([getDefectAnalytics(), getInspections({ limit: 6 })])
      .then(([defectData, history]) => {
        setDefects(defectData)
        setLatest(history.items || [])
      })
      .catch((err) => setError(err.message))
  }, [summary?.total_inspections])

  const total = summary?.total_inspections ?? 0
  const confidence = summary?.model_confidence

  return (
    <div className="page dashboard-page">
      <PageHeader
        title="Vision Quality Inspection"
        subtitle="Real-time AI inspection for manufacturing quality assurance."
        actions={
          <>
            <label className="line-selector">
              <span className="mono">LINE</span>
              <select defaultValue="steel-04">
                <option value="steel-04">Steel · Plant 04</option>
              </select>
            </label>
            <button type="button" className="btn icon-btn" title="Calibration is managed by the model registry" onClick={() => navigate('model-registry')}>
              <Icon name="scan" size={17} />
            </button>
            <button type="button" className="btn icon-btn" title="Open settings" onClick={() => navigate('settings')}>
              <Icon name="settings" size={17} />
            </button>
          </>
        }
      />

      {error && <div className="alert error"><Icon name="alert" size={16} /> {error}</div>}

      <div className="kpi-grid">
        <KpiCard label="Total Inspections" value={total.toLocaleString()} delta={total ? `${summary?.inspections_last_7d || 0} in last 7 days` : 'No records yet'} icon="scan" tone="indigo" />
        <KpiCard label="Pass" value={(summary?.pass_count || 0).toLocaleString()} delta={total ? pct((summary?.pass_count || 0) / total) : '—'} tone="pass" icon="check" />
        <KpiCard label="Review" value={(summary?.review_count || 0).toLocaleString()} delta={total ? pct((summary?.review_count || 0) / total) : '—'} tone="review" icon="alert" />
        <KpiCard label="Reject" value={(summary?.reject_count || 0).toLocaleString()} delta={total ? pct((summary?.reject_count || 0) / total) : '—'} tone="reject" icon="x" />
        <KpiCard label="Inspection Rate" value={`${summary?.inspection_rate_per_hour ?? 0}`} delta="inspections / hour · 24h" tone="blue" icon="timer" />
        <KpiCard label="Model Confidence" value={confidence == null ? '—' : pct(confidence)} delta={confidence == null ? 'No detections yet' : `${summary?.detections_last_7d || 0} detections sampled`} icon="performance" tone="violet" />
      </div>

      <div className="dashboard-grid">
        <Card
          className="span-8 latest-panel"
          title="Latest inspection"
          subtitle="Evidence retained with model and threshold version"
          action={<button type="button" className="btn ghost small" onClick={() => navigate('history')}>Full history <Icon name="arrow" size={13} /></button>}
        >
          {latest[0] ? (
            <>
              <InspectionViewer inspection={latest[0]} />
              <div className="latest-meta">
                <div><span>Decision</span><StatusBadge decision={latest[0].decision} /></div>
                <div><span>Defects</span><strong>{latest[0].detections?.length || 0}</strong></div>
                <div><span>Inference</span><strong>{ms(latest[0].inference_ms)}</strong></div>
                <div><span>Model</span><strong>{latest[0].model_name}</strong></div>
                <button type="button" className="btn ghost small" onClick={() => navigate(`inspection/${latest[0].id}`)}>Open record</button>
              </div>
            </>
          ) : (
            <EmptyState
              icon="scan"
              title="No inspections recorded"
              message="The dashboard intentionally does not invent production metrics. Run the first image inspection to populate KPIs, history and analytics."
              action={<button type="button" className="btn primary" onClick={() => navigate('image-inspection')}><Icon name="scan" size={16} /> Open image inspection</button>}
            />
          )}
        </Card>

        <Card
          className="span-4 recent-defects"
          title="Recent defects"
          subtitle="Latest detections across records"
          action={<span className="card-count">{(defects?.recent_defects || []).length}</span>}
        >
          {(defects?.recent_defects || []).length ? (
            <div className="defect-feed">
              {defects.recent_defects.slice(0, 5).map((defect, index) => (
                <button type="button" key={`${defect.inspection_id}-${index}`} className="defect-row" onClick={() => navigate(`inspection/${defect.inspection_id}`)}>
                  <span className="defect-thumb">
                    {defect.annotated_path ? <img src={`/inspection-media/${defect.annotated_path.split('\\').pop().split('/').pop()}`} alt="" /> : <Icon name="image" size={15} />}
                  </span>
                  <span className="defect-main">
                    <strong>{defect.class?.replace(/_/g, ' ')}</strong>
                    <small>{defect.model_name} · {formatDate(defect.created_at)}</small>
                  </span>
                  <span className="defect-side">
                    <b>{pct(defect.confidence, 0)}</b>
                    <StatusBadge decision={defect.decision} size="small" />
                  </span>
                </button>
              ))}
            </div>
          ) : <EmptyState icon="alert" title="No defects recorded" message="Recent detections appear here after inspection." />}
        </Card>

        <Card className="span-5" title="Inspection decisions" subtitle="Stored outcomes">
          <DecisionDonut data={summary?.by_decision || []} />
        </Card>

        <Card className="span-7" title="Defect categories" subtitle="Detections grouped by trained class">
          <DefectBarChart data={defects?.by_class || []} />
        </Card>

        <Card className="span-8" title="Inspection activity" subtitle="Daily volume and rejects">
          <TimelineChart data={defects?.timeline || []} />
        </Card>

        <Card className="span-4 model-performance-card" title="Active model" subtitle="Measured evaluation results">
          {active ? (
            <>
              <div className="active-model-head">
                <span className="model-orb"><Icon name="model" size={20} /></span>
                <div><strong>{active.name}</strong><span>v{active.version} · {active.architecture}</span></div>
                <span className="active-dot">Active</span>
              </div>
              <div className="model-score-grid">
                <div><span>Precision</span><strong>{pct(active.metrics?.precision)}</strong></div>
                <div><span>Recall</span><strong>{pct(active.metrics?.recall)}</strong></div>
                <div><span>F1 score</span><strong>{pct(active.metrics?.f1)}</strong></div>
                <div><span>mAP50</span><strong>{pct(active.metrics?.map50)}</strong></div>
                <div><span>mAP50-95</span><strong>{pct(active.metrics?.map50_95)}</strong></div>
                <div><span>Size</span><strong>{active.onnx_size_mb ? `${active.onnx_size_mb.toFixed(1)} MB` : '—'}</strong></div>
              </div>
              <div className="model-footer">
                <span>Gate <b>{active.confidence_threshold}</b></span>
                <span>Latency <b>{active.latency?.p50_ms ? `${active.latency.p50_ms.toFixed(1)} ms` : 'measure on use'}</b></span>
              </div>
              <button type="button" className="btn secondary full" onClick={() => navigate('model-registry')}>Manage models</button>
            </>
          ) : <EmptyState icon="model" title="No active model" />}
        </Card>
      </div>
    </div>
  )
}
