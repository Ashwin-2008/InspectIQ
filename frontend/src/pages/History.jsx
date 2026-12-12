import { useEffect, useState } from 'react'
import { getInspections } from '../api'
import Icon from '../components/Icon'
import { Card, EmptyState, PageHeader, SeverityPill, StatusBadge, formatDate, ms, pct } from '../components/ui'

const DECISIONS = ['', 'PASS', 'MANUAL_REVIEW', 'REJECT']
const CLASSES = ['', 'crazing', 'inclusion', 'patches', 'pitted_surface', 'rolled-in_scale', 'scratches']

export default function History({ models, navigate }) {
  const [filters, setFilters] = useState({ decision: '', model_id: '', defect_class: '', source_type: '', product: '', production_batch: '', severity: '' })
  const [data, setData] = useState({ items: [], total: 0 })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [offset, setOffset] = useState(0)
  const limit = 20

  async function load(nextOffset = 0) {
    setLoading(true)
    setError('')
    try {
      const result = await getInspections({ ...filters, limit, offset: nextOffset })
      setData(result)
      setOffset(nextOffset)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load(0) }, [])

  function submit(event) {
    event.preventDefault()
    load(0)
  }

  function exportCsv() {
    const header = ['Inspection ID', 'Timestamp', 'Decision', 'Severity', 'Model', 'Model Version', 'Confidence Gate', 'Defects', 'Product', 'Batch']
    const rows = data.items.map((item) => [item.id, item.created_at, item.final_decision || item.decision, item.severity, item.model_name, item.model_version, item.confidence_threshold, item.detections?.length || 0, item.product || '', item.production_batch || ''])
    const csv = [header, ...rows].map((row) => row.map((value) => `"${String(value ?? '').replace(/"/g, '""')}"`).join(',')).join('\n')
    const link = document.createElement('a')
    link.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv' }))
    link.download = 'inspectiq-inspections.csv'
    link.click()
    URL.revokeObjectURL(link.href)
  }

  return (
    <div className="page">
      <PageHeader
        title="Inspection History"
        subtitle="Every stored inspection retains its model, version, confidence gate and decision evidence."
        actions={
          <>
            <button type="button" className="btn secondary" disabled={!data.items.length} onClick={exportCsv}><Icon name="download" size={16} /> Export page</button>
            <button type="button" className="btn primary" onClick={() => navigate('image-inspection')}><Icon name="plus" size={16} /> New inspection</button>
          </>
        }
      />

      <Card className="filter-card" flush>
        <form className="filter-bar" onSubmit={submit}>
          <div className="filter-field"><label>Decision</label><select value={filters.decision} onChange={(event) => setFilters({ ...filters, decision: event.target.value })}>{DECISIONS.map((value) => <option key={value} value={value}>{value ? value.replace('_', ' ') : 'All decisions'}</option>)}</select></div>
          <div className="filter-field"><label>Model</label><select value={filters.model_id} onChange={(event) => setFilters({ ...filters, model_id: event.target.value })}><option value="">All models</option>{models.map((model) => <option key={model.id} value={model.id}>{model.name}</option>)}</select></div>
          <div className="filter-field"><label>Defect</label><select value={filters.defect_class} onChange={(event) => setFilters({ ...filters, defect_class: event.target.value })}>{CLASSES.map((value) => <option key={value} value={value}>{value ? value.replace(/_/g, ' ') : 'All defects'}</option>)}</select></div>
          <div className="filter-field"><label>Severity</label><select value={filters.severity} onChange={(event) => setFilters({ ...filters, severity: event.target.value })}><option value="">All</option><option value="high">High</option><option value="medium">Medium</option><option value="low">Low</option></select></div>
          <div className="filter-field"><label>Source</label><select value={filters.source_type} onChange={(event) => setFilters({ ...filters, source_type: event.target.value })}><option value="">All sources</option><option value="image">Image</option><option value="video">Video</option><option value="sample">Sample</option></select></div>
          <div className="filter-field"><label>Product</label><input value={filters.product} placeholder="Any product" onChange={(event) => setFilters({ ...filters, product: event.target.value })} /></div>
          <div className="filter-field"><label>Batch</label><input value={filters.production_batch} placeholder="Any batch" onChange={(event) => setFilters({ ...filters, production_batch: event.target.value })} /></div>
          <button className="btn primary" type="submit"><Icon name="filter" size={15} /> Apply</button>
          <button className="btn ghost" type="button" onClick={() => { setFilters({ decision: '', model_id: '', defect_class: '', source_type: '', product: '', production_batch: '', severity: '' }); load(0) }}>Reset</button>
        </form>
      </Card>

      {error && <div className="alert error"><Icon name="alert" size={16} /> {error}</div>}

      <Card className="history-table-card" title={`Inspection records`} subtitle={`${data.total} matching record${data.total === 1 ? '' : 's'}`} action={<span className="mono muted-text">PAGE {offset / limit + 1}</span>} flush>
        {loading ? <div className="table-loading"><i className="spinner" /> Loading inspection records…</div> : data.items.length ? (
          <div className="table-wrap">
            <table className="history-table">
              <thead><tr><th>Inspection</th><th>Timestamp</th><th>Decision</th><th>Defects</th><th>Model</th><th>Gate</th><th>Severity</th><th>Latency</th><th /></tr></thead>
              <tbody>
                {data.items.map((item) => (
                  <tr key={item.id} onClick={() => navigate(`inspection/${item.id}`)} className="clickable-row">
                    <td>
                      <span className="thumb-cell">{item.annotated_url ? <img src={item.annotated_url} alt="" /> : <Icon name="image" size={15} />}</span>
                      <span className="id-cell"><strong>{item.id}</strong><small>{item.source_type} · {item.original_filename || 'capture'}</small></span>
                    </td>
                    <td>{formatDate(item.created_at)}</td>
                    <td><StatusBadge decision={item.final_decision || item.decision} size="small" /></td>
                    <td><strong>{item.detections?.length || 0}</strong><small>{item.defects?.[0]?.class?.replace(/_/g, ' ') || 'clear'}</small></td>
                    <td>{item.model_name}<small>v{item.model_version}</small></td>
                    <td className="mono">{item.confidence_threshold}</td>
                    <td><SeverityPill severity={item.severity} /></td>
                    <td>{ms(item.inference_ms)}</td>
                    <td><Icon name="chevron" size={16} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : <EmptyState icon="history" title="No matching inspections" message="Adjust the filters or run a new image inspection." action={<button className="btn secondary" onClick={() => navigate('image-inspection')}>Open inspection</button>} />}
        <div className="pagination">
          <span>{data.total ? `${offset + 1}–${Math.min(offset + limit, data.total)} of ${data.total}` : '0 records'}</span>
          <div>
            <button className="btn ghost small" disabled={offset === 0} onClick={() => load(Math.max(0, offset - limit))}>Previous</button>
            <button className="btn ghost small" disabled={offset + limit >= data.total} onClick={() => load(offset + limit)}>Next</button>
          </div>
        </div>
      </Card>
    </div>
  )
}
