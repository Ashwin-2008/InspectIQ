import { useEffect, useState } from 'react'
import { getDefectAnalytics, getSummary } from '../api'
import { CLASS_LABEL, DecisionDonut, DefectBarChart, TimelineChart } from '../components/Charts'
import Icon from '../components/Icon'
import { Card, EmptyState, PageHeader, SeverityPill, formatDate, pct } from '../components/ui'

export default function DefectAnalytics({ refreshSummary }) {
  const [summary, setSummary] = useState(null)
  const [defects, setDefects] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    Promise.all([getSummary(), getDefectAnalytics()])
      .then(([summaryData, defectData]) => { setSummary(summaryData); setDefects(defectData); refreshSummary() })
      .catch((err) => setError(err.message))
  }, [])

  if (error) return <div className="page"><div className="alert error"><Icon name="alert" size={16} /> {error}</div></div>

  const byClass = defects?.by_class || []
  const bySeverity = defects?.by_severity || []
  const total = summary?.total_inspections || 0

  return (
    <div className="page">
      <PageHeader title="Defect Analytics" subtitle="Production evidence aggregated from stored inspection outcomes — never estimated client-side." />

      <div className="analytics-strip">
        <div><span>Total inspections</span><strong>{total.toLocaleString()}</strong><small>{summary?.inspections_last_7d || 0} in the last 7 days</small></div>
        <div><span>Defect detections</span><strong>{summary?.total_detections || 0}</strong><small>{total ? (summary.total_detections / total).toFixed(2) : '0.00'} per inspection</small></div>
        <div><span>Reject rate</span><strong>{total ? pct(summary.reject_count / total) : '—'}</strong><small>{summary?.reject_count || 0} rejects</small></div>
        <div><span>Pending review</span><strong>{summary?.pending_reviews || 0}</strong><small>Human gate queue</small></div>
      </div>

      <div className="two-col">
        <Card title="Defect mix" subtitle="Detection count per trained class">
          <DefectBarChart data={byClass} height={270} />
        </Card>
        <Card title="Decision distribution" subtitle="Stored inspection outcomes">
          <DecisionDonut data={summary?.by_decision || []} height={270} />
        </Card>
      </div>

      <div className="two-col">
        <Card title="Inspection volume" subtitle="Daily inspections and rejected records">
          <TimelineChart data={defects?.timeline || []} height={270} />
        </Card>
        <Card title="Severity distribution" subtitle="Decision-engine severity policy">
          {bySeverity.length ? (
            <div className="severity-list">
              {bySeverity.map((row) => (
                <div key={row.severity} className="severity-row">
                  <SeverityPill severity={row.severity} />
                  <div className="severity-bar"><span style={{ width: `${total ? (row.n / Math.max(...bySeverity.map((item) => item.n))) * 100 : 0}%` }} /></div>
                  <strong>{row.n}</strong>
                </div>
              ))}
            </div>
          ) : <EmptyState icon="analytics" title="No severity data" />}
        </Card>
      </div>

      <Card title="Class performance in production" subtitle="Observed detections, confidence and latest occurrence" flush>
        {byClass.length ? (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Defect class</th><th>Detections</th><th>Records affected</th><th>Average confidence</th><th>High severity</th><th>Latest seen</th></tr></thead>
              <tbody>
                {byClass.map((row) => (
                  <tr key={row.class}>
                    <td><strong>{CLASS_LABEL[row.class] || row.class}</strong><small>{row.class}</small></td>
                    <td>{row.n}</td><td>{row.inspections}</td>
                    <td>{pct(row.avg_confidence)}</td><td>{row.high_severity}</td>
                    <td>{formatDate(row.latest_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : <EmptyState icon="analytics" title="No production detections yet" message="Class analytics populate after image or video inspections are stored." />}
      </Card>
    </div>
  )
}
