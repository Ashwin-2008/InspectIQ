import { useEffect, useState } from 'react'
import { getCapabilities, getHealth } from '../api'
import Icon from '../components/Icon'
import { Card, PageHeader } from '../components/ui'

export default function Settings({ models, activeId, capabilities }) {
  const [health, setHealth] = useState(null)
  const [caps, setCaps] = useState(capabilities)
  const [error, setError] = useState('')
  const active = models.find((model) => model.id === activeId)

  useEffect(() => {
    getHealth().then(setHealth).catch((err) => setError(err.message))
    getCapabilities().then(setCaps).catch((err) => setError(err.message))
  }, [])

  return (
    <div className="page">
      <PageHeader title="Settings" subtitle="Runtime configuration exposed by the local inspection service." />

      {error && <div className="alert error"><Icon name="alert" size={16} /> {error}</div>}

      <div className="two-col">
        <Card title="Inspection service" subtitle="Local FastAPI runtime">
          <div className="context-list">
            <div><span>Service status</span><b className={health?.status === 'ok' ? 'review-complete' : ''}>{health?.status || 'unknown'}</b></div>
            <div><span>Service version</span><b>{health?.version || '—'}</b></div>
            <div><span>Inference runtime</span><b>{health?.runtime || 'ONNX Runtime CPU'}</b></div>
            <div><span>Active model</span><b>{active?.name || health?.active_model || '—'}</b></div>
            <div><span>Model version</span><b>{active ? `v${active.version}` : '—'}</b></div>
            <div><span>Confidence gate</span><b className="mono">{active?.confidence_threshold ?? '—'}</b></div>
            <div><span>Database</span><b className="mono">artifacts/inspectiq.db</b></div>
            <div><span>Authentication</span><b>Not implemented · local deployment</b></div>
          </div>
        </Card>

        <Card title="Capability contract" subtitle="What this build can honestly do">
          <div className="capability-list">
            {Object.entries(caps || {}).map(([key, value]) => {
              const available = value?.available ?? Boolean(value)
              return (
                <div key={key}>
                  <span><Icon name={available ? 'check' : 'x'} size={15} /> {key.replace(/_/g, ' ')}</span>
                  <b className={available ? 'ok' : ''}>{available ? 'Available' : 'Unavailable'}</b>
                </div>
              )
            })}
          </div>
        </Card>
      </div>

      <Card title="Decision policy" subtitle="Configured server-side; confidence is never used as severity">
        <div className="policy-grid">
          <div><span>Policy version</span><b className="mono">decision_rules/v1</b></div>
          <div><span>Uncertainty margin</span><b className="mono">0.05</b></div>
          <div><span>Area escalation</span><b className="mono">0.30</b></div>
          <div><span>Human confirmation</span><b>Required for reject</b></div>
        </div>
        <p className="form-note"><Icon name="note" size={14} /> Policy changes must be made in <code>backend/config/decision_rules.yaml</code> and will be reflected as a new policy version in future inspection records.</p>
      </Card>
    </div>
  )
}
