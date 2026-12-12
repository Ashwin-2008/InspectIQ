/* Design-system primitives shared by every InspectIQ page. */
import Icon from './Icon'

export function Card({ title, subtitle, action, children, className = '', flush = false }) {
  return (
    <section className={`card ${className}`}>
      {(title || action) && (
        <header className="card-head">
          <div>
            {title && <h2>{title}</h2>}
            {subtitle && <p>{subtitle}</p>}
          </div>
          {action}
        </header>
      )}
      <div className={flush ? 'card-body flush' : 'card-body'}>{children}</div>
    </section>
  )
}

export function PageHeader({ title, subtitle, actions }) {
  return (
    <header className="page-head">
      <div>
        <h1>{title}</h1>
        {subtitle && <p>{subtitle}</p>}
      </div>
      {actions && <div className="page-actions">{actions}</div>}
    </header>
  )
}

const DECISION_LABEL = { PASS: 'Pass', MANUAL_REVIEW: 'Manual review', REJECT: 'Reject' }

export function StatusBadge({ decision }) {
  const key = (decision || '').toUpperCase()
  return (
    <span className={`badge ${key ? key.toLowerCase() : 'idle'}`}>
      {DECISION_LABEL[key] || 'Pending'}
    </span>
  )
}

export function SeverityPill({ severity }) {
  if (!severity || severity === 'none') return <span className="sev none">—</span>
  return <span className={`sev ${severity}`}>{severity}</span>
}

export function EmptyState({ icon = 'image', title, message, action }) {
  return (
    <div className="empty">
      <span className="empty-icon"><Icon name={icon} size={26} /></span>
      <strong>{title}</strong>
      {message && <p>{message}</p>}
      {action}
    </div>
  )
}

export function Spinner({ label = 'Loading' }) {
  return (
    <span className="spinner-row">
      <span className="spinner" aria-hidden="true" />
      {label}
    </span>
  )
}

export function ProgressBar({ value, tone = 'indigo' }) {
  const clamped = Math.min(1, Math.max(0, Number(value) || 0))
  return (
    <span className={`progress ${tone}`} role="progressbar" aria-valuenow={Math.round(clamped * 100)}
      aria-valuemin={0} aria-valuemax={100}>
      <span style={{ width: `${clamped * 100}%` }} />
    </span>
  )
}

export function pct(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—'
  return `${(Number(value) * 100).toFixed(1)}%`
}

export function ms(value) {
  if (value === null || value === undefined) return '—'
  return `${Number(value).toFixed(0)} ms`
}

export function formatDate(value) {
  if (!value) return '—'
  return new Date(value).toLocaleString(undefined, {
    month: 'short', day: '2-digit', hour: '2-digit', minute: '2-digit',
  })
}
