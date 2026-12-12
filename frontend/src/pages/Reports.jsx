import { useEffect, useState } from 'react'
import { getInspections, getSummary } from '../api'
import Icon from '../components/Icon'
import { Card, EmptyState, PageHeader, StatusBadge, formatDate, pct } from '../components/ui'

export default function Reports({ navigate }) {
  const [summary, setSummary] = useState(null)
  const [records, setRecords] = useState([])
  const [error, setError] = useState('')

  useEffect(() => {
    Promise.all([getSummary(), getInspections({ limit: 100 })]).then(([summaryData, history]) => {
      setSummary(summaryData)
      setRecords(history.items || [])
    }).catch((err) => setError(err.message))
  }, [])

  function downloadReport() {
    const lines = [
      'InspectIQ Quality Inspection Report',
      `Generated,${new Date().toISOString()}`,
      `Total inspections,${summary?.total_inspections || 0}`,
      `Pass,${summary?.pass_count || 0}`,
      `Review,${summary?.review_count || 0}`,
      `Reject,${summary?.reject_count || 0}`,
      `Pending human reviews,${summary?.pending_reviews || 0}`,
      '',
      'Inspection ID,Timestamp,Decision,Final Decision,Model,Version,Gate,Defects,Severity',
      ...records.map((record) => [record.id, record.created_at, record.decision, record.final_decision || '', record.model_name, record.model_version, record.confidence_threshold, record.detections?.length || 0, record.severity].map((value) => `"${String(value ?? '').replace(/"/g, '""')}"`).join(',')),
    ]
    const link = document.createElement('a')
    link.href = URL.createObjectURL(new Blob([lines.join('\n')], { type: 'text/csv' }))
    link.download = `inspectiq-quality-report-${new Date().toISOString().slice(0, 10)}.csv`
    link.click()
    URL.revokeObjectURL(link.href)
  }

  return (
    <div className="page">
      <PageHeader
        title="Quality Reports"
        subtitle="Generate a disposition report from actual stored inspection records."
        actions={<button className="btn primary" disabled={!records.length} onClick={downloadReport}><Icon name="download" size={16} /> Export CSV report</button>}
      />

      {error && <div className="alert error"><Icon name="alert" size={16} /> {error}</div>}

      <div className="report-layout">
        <Card className="report-cover" title="Inspection summary" subtitle={`Snapshot generated ${formatDate(summary?.generated_at)}`}>
          <div className="report-kpis">
            <div><span>Total records</span><strong>{summary?.total_inspections || 0}</strong></div>
            <div><span>Pass</span><strong>{summary?.pass_count || 0}</strong></div>
            <div><span>Review</span><strong>{summary?.review_count || 0}</strong></div>
            <div><span>Reject</span><strong>{summary?.reject_count || 0}</strong></div>
            <div><span>Reject rate</span><strong>{summary?.total_inspections ? pct(summary.reject_count / summary.total_inspections) : '—'}</strong></div>
            <div><span>Avg confidence</span><strong>{pct(summary?.model_confidence)}</strong></div>
          </div>
          <div className="report-provenance">
            <h3>Evaluation provenance</h3>
            <p>Model metrics displayed in InspectIQ are historical held-out evaluation results supplied with the trained checkpoints. They are not guarantees of future production performance.</p>
            <div><span>Dataset scope</span><b>NEU-DET steel surface defects · 6 classes</b></div>
            <div><span>Inference runtime</span><b>ONNX Runtime · CPU execution</b></div>
            <div><span>Decision policy</span><b>Class severity + area escalation; confidence is an uncertainty signal only</b></div>
          </div>
        </Card>

        <Card title="Recent records" subtitle="Latest 12 records included in this report" flush>
          {records.length ? (
            <div className="table-wrap">
              <table>
                <thead><tr><th>Record</th><th>Decision</th><th>Model</th><th>Defects</th></tr></thead>
                <tbody>
                  {records.slice(0, 12).map((record) => (
                    <tr key={record.id} className="clickable-row" onClick={() => navigate(`inspection/${record.id}`)}>
                      <td><strong className="mono">{record.id}</strong><small>{formatDate(record.created_at)}</small></td>
                      <td><StatusBadge decision={record.final_decision || record.decision} size="small" /></td>
                      <td>{record.model_name}<small>v{record.model_version}</small></td>
                      <td>{record.detections?.length || 0}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : <EmptyState icon="report" title="No inspection records" message="Reports require stored inspections." />}
        </Card>
      </div>
    </div>
  )
}
