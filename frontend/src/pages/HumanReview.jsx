import { useEffect, useState } from 'react'
import { getInspections } from '../api'
import Icon from '../components/Icon'
import { Card, EmptyState, PageHeader, SeverityPill, StatusBadge, formatDate, pct } from '../components/ui'

export default function HumanReview({ navigate, summary }) {
  const [records, setRecords] = useState([])
  const [error, setError] = useState('')
  const [tab, setTab] = useState('PENDING')

  useEffect(() => {
    getInspections({ review_status: tab, limit: 50 })
      .then((data) => setRecords(data.items || []))
      .catch((err) => setError(err.message))
  }, [tab])

  return (
    <div className="page">
      <PageHeader
        title="Human Review"
        subtitle="The model decision is advisory. Reviewers confirm the final disposition; the model prediction is never overwritten."
        actions={<span className="queue-count"><Icon name="review" size={15} /> {summary?.pending_reviews || 0} pending</span>}
      />

      {error && <div className="alert error"><Icon name="alert" size={16} /> {error}</div>}

      <div className="segmented">
        <button type="button" className={tab === 'PENDING' ? 'active' : ''} onClick={() => setTab('PENDING')}>Pending queue</button>
        <button type="button" className={tab === 'COMPLETED' ? 'active' : ''} onClick={() => setTab('COMPLETED')}>Completed</button>
      </div>

      {records.length ? (
        <div className="review-grid">
          {records.map((record) => (
            <Card key={record.id} className="review-card">
              <div className="review-card-media">
                {record.annotated_url ? <img src={record.annotated_url} alt="Inspected surface" /> : <span><Icon name="image" size={22} /></span>}
                <StatusBadge decision={record.final_decision || record.decision} />
              </div>
              <div className="review-card-body">
                <div className="review-card-top">
                  <span className="mono">{record.id}</span>
                  <span>{formatDate(record.created_at)}</span>
                </div>
                <h2>{record.detections?.length || 0} defect{record.detections?.length === 1 ? '' : 's'} detected</h2>
                <p>{record.detections?.slice(0, 2).map((defect) => defect.class.replace(/_/g, ' ')).join(' · ') || 'No detections above gate'}</p>
                <div className="review-card-meta">
                  <SeverityPill severity={record.severity} />
                  <span>{record.model_name}</span>
                  <span>gate {record.confidence_threshold}</span>
                  {record.detections?.[0] && <span>{pct(record.detections[0].confidence)} top</span>}
                </div>
                <div className="review-card-actions">
                  {record.review_status === 'PENDING'
                    ? <button type="button" className="btn primary small" onClick={() => navigate(`inspection/${record.id}`)}>Review record</button>
                    : <button type="button" className="btn secondary small" onClick={() => navigate(`inspection/${record.id}`)}>Open disposition</button>}
                  <button type="button" className="btn ghost small" onClick={() => navigate(`inspection/${record.id}`)}>Evidence <Icon name="arrow" size={12} /></button>
                </div>
              </div>
            </Card>
          ))}
        </div>
      ) : (
        <Card><EmptyState icon="review" title={tab === 'PENDING' ? 'Review queue is clear' : 'No completed reviews'} message={tab === 'PENDING' ? 'New inspection records that require human confirmation will appear here.' : 'Completed dispositions appear here.'} /></Card>
      )}
    </div>
  )
}
