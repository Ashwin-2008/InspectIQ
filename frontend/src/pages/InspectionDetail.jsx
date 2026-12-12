import { useEffect, useState } from 'react'
import { getInspection, reviewInspection } from '../api'
import Icon from '../components/Icon'
import InspectionViewer from '../components/InspectionViewer'
import { Card, EmptyState, PageHeader, SeverityPill, Spinner, StatusBadge, formatDate, ms, pct } from '../components/ui'

export default function InspectionDetail({ inspectionId, navigate, refreshSummary }) {
  const [record, setRecord] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [reviewed, setReviewed] = useState(false)
  const [review, setReview] = useState({ decision: 'PASS', reviewer: 'Quality reviewer', notes: '' })

  useEffect(() => {
    setLoading(true)
    getInspection(inspectionId)
      .then((data) => {
        setRecord(data)
        const suggested = data.final_decision || (data.decision === 'MANUAL_REVIEW' ? 'PASS' : data.decision)
        setReview((current) => ({ ...current, decision: suggested }))
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false))
  }, [inspectionId])

  async function submitReview(event) {
    event.preventDefault()
    try {
      const updated = await reviewInspection(inspectionId, review)
      setRecord(updated)
      setReviewed(true)
      refreshSummary()
    } catch (err) {
      setError(err.message)
    }
  }

  if (loading) return <div className="page"><div className="table-loading"><i className="spinner" /> Loading inspection…</div></div>
  if (error) return <div className="page"><div className="alert error"><Icon name="alert" size={16} /> {error}</div></div>
  if (!record) return <div className="page"><EmptyState icon="history" title="Inspection not found" /></div>

  const detections = record.detections || []
  const summary = record.video_summary || null

  return (
    <div className="page inspection-detail-page">
      <PageHeader
        title="Inspection Record"
        subtitle={record.id}
        actions={
          <>
            <button type="button" className="btn secondary" onClick={() => navigate('history')}><Icon name="history" size={16} /> Back to history</button>
            {record.image_url && <a className="btn ghost" href={record.image_url} target="_blank" rel="noreferrer"><Icon name="download" size={15} /> Original</a>}
            {record.annotated_url && <a className="btn ghost" href={record.annotated_url} target="_blank" rel="noreferrer"><Icon name="download" size={15} /> Annotated</a>}
          </>
        }
      />

      <div className="detail-summary-bar">
        <div><span>Decision</span><StatusBadge decision={record.final_decision || record.decision} /></div>
        <div><span>Severity</span><SeverityPill severity={record.severity} /></div>
        <div><span>Human review</span><b className={record.review_status === 'COMPLETED' ? 'review-complete' : ''}>{record.review_status}</b></div>
        <div><span>Timestamp</span><b>{formatDate(record.created_at)}</b></div>
        <div><span>Model</span><b>{record.model_name} v{record.model_version}</b></div>
        <div><span>Confidence gate</span><b className="mono">{record.confidence_threshold}</b></div>
        <div><span>Processing</span><b>{ms(record.processing_ms)}</b></div>
      </div>

      <div className="detail-grid">
        <Card className="span-8" title="Visual evidence" subtitle="Original and server-annotated frame">
          <InspectionViewer inspection={record} />
        </Card>

        <div className="span-4 detail-side">
          <Card title="Decision rationale" subtitle={`Policy ${record.policy_version || '—'}`}>
            <div className="reason-list">
              {(record.reasons || []).map((reason) => <div key={reason}><Icon name="alert" size={14} /><span>{reason}</span></div>)}
            </div>
            <div className="trace-block">
              <div><span>Inspection ID</span><code>{record.id}</code></div>
              <div><span>Model</span><code>{record.model_name} · v{record.model_version}</code></div>
              <div><span>Model ID</span><code>{record.model_id}</code></div>
              <div><span>Confidence gate</span><code>{record.confidence_threshold}</code></div>
              <div><span>Policy</span><code>{record.policy_version}</code></div>
            </div>
          </Card>

          <Card title="Human review" subtitle="Record the final quality decision">
            {reviewed ? (
              <div className="alert success"><Icon name="check" size={16} /> Review saved as {record.final_decision?.replace('_', ' ')} by {record.reviewer}.</div>
            ) : (
              <form className="review-form" onSubmit={submitReview}>
                <div className="field"><label htmlFor="review-decision">Final decision</label>
                  <select id="review-decision" value={review.decision} onChange={(event) => setReview({ ...review, decision: event.target.value })}>
                    <option value="PASS">Pass</option><option value="MANUAL_REVIEW">Manual review</option><option value="REJECT">Reject</option>
                  </select>
                </div>
                <div className="field"><label htmlFor="review-notes">Reviewer notes</label><textarea id="review-notes" rows="3" value={review.notes} onChange={(event) => setReview({ ...review, notes: event.target.value })} placeholder="Optional evidence or disposition" /></div>
                <button type="submit" className="btn primary full"><Icon name="check" size={15} /> Confirm review</button>
              </form>
            )}
            {record.reviewed_at && <p className="form-note">Last reviewed {formatDate(record.reviewed_at)} by {record.reviewer}.</p>}
          </Card>
        </div>
      </div>

      <div className="two-col">
        <Card title={`Defect detections · ${detections.length}`} subtitle="Class, confidence, severity and bounding box" flush>
          {detections.length ? (
            <div className="table-wrap">
              <table>
                <thead><tr><th>ID</th><th>Class</th><th>Confidence</th><th>Severity</th><th>Uncertain</th><th>Bounding box</th><th>Area</th></tr></thead>
                <tbody>
                  {detections.map((defect) => (
                    <tr key={defect.id}>
                      <td className="mono">{defect.id}</td>
                      <td><strong>{defect.class.replace(/_/g, ' ')}</strong></td>
                      <td>{pct(defect.confidence)}</td>
                      <td><SeverityPill severity={defect.severity} /></td>
                      <td>{defect.uncertain ? <span className="warn-text">Near gate</span> : '—'}</td>
                      <td className="mono">{defect.bbox?.map((value) => Math.round(value)).join(' · ')}</td>
                      <td>{pct(defect.area_ratio, 2)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : <EmptyState icon="check" title="No defects above the gate" message="This record is a clear surface result by the active model." />}
        </Card>

        <Card title="Inspection context" subtitle="Traceability fields persisted with this record">
          <div className="context-list">
            <div><span>Industry</span><b>{record.industry || '—'}</b></div>
            <div><span>Product</span><b>{record.product || '—'}</b></div>
            <div><span>Production batch</span><b>{record.production_batch || '—'}</b></div>
            <div><span>Profile</span><b>{record.inspection_profile || '—'}</b></div>
            <div><span>Source</span><b>{record.source_type}</b></div>
            <div><span>Original file</span><b>{record.original_filename || '—'}</b></div>
            <div><span>Image dimensions</span><b>{record.image_width} × {record.image_height}</b></div>
            <div><span>Inference</span><b>{ms(record.inference_ms)}</b></div>
            <div><span>Human gate</span><b>{record.requires_human_confirmation ? 'Required / advisory' : 'Not required'}</b></div>
          </div>
          {record.review_notes && <div className="review-note"><strong>Reviewer notes</strong><p>{record.review_notes}</p></div>}
        </Card>
      </div>

      {summary && (
        <Card title="Video frame timeline" subtitle={`${summary.sampled_frames} sampled frames of ${summary.source_frames}`} flush>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Frame</th><th>Timestamp</th><th>Decision</th><th>Defects</th><th>Top confidence</th><th>Inference</th></tr></thead>
              <tbody>
                {summary.timeline.map((frame) => (
                  <tr key={frame.frame}>
                    <td className="mono">#{frame.frame}</td><td>{frame.timestamp_s}s</td>
                    <td><StatusBadge decision={frame.decision} size="small" /></td>
                    <td>{frame.defects}</td><td>{frame.top_confidence ? pct(frame.top_confidence) : '—'}</td><td>{ms(frame.inference_ms)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  )
}
