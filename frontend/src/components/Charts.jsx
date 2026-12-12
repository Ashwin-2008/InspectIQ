import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { EmptyState } from './ui'

export const CLASS_LABEL = {
  crazing: 'Crazing',
  inclusion: 'Inclusion',
  patches: 'Patches',
  pitted_surface: 'Pitted surface',
  'rolled-in_scale': 'Rolled-in scale',
  scratches: 'Scratches',
}

const GRID = '#1B2D40'
const MUTED = '#64748B'

function TooltipStyle({ active, payload, label }) {
  if (!active || !payload?.length) return null
  return (
    <div className="chart-tooltip">
      <strong>{label}</strong>
      {payload.map((entry) => (
        <span key={entry.dataKey}>
          <i style={{ background: entry.color }} /> {entry.name}: <b>{entry.value}</b>
        </span>
      ))}
    </div>
  )
}

export function DefectBarChart({ data = [], height = 230 }) {
  if (!data.length) return <EmptyState icon="analytics" title="No defect data yet" message="Run an inspection to populate the defect breakdown." />
  const rows = data.map((row) => ({ ...row, label: CLASS_LABEL[row.class] || row.class }))
  return (
    <div style={{ height }} className="chart-box">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} margin={{ top: 6, right: 6, left: -18, bottom: 0 }}>
          <CartesianGrid stroke={GRID} strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="label" tick={{ fill: MUTED, fontSize: 11 }} tickLine={false} axisLine={{ stroke: GRID }} interval={0} />
          <YAxis tick={{ fill: MUTED, fontSize: 11 }} tickLine={false} axisLine={false} allowDecimals={false} />
          <Tooltip content={<TooltipStyle />} cursor={{ fill: 'rgba(81,69,229,.08)' }} />
          <Bar dataKey="n" name="Detections" fill="#5145E5" radius={[4, 4, 0, 0]} maxBarSize={38} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

export function DecisionDonut({ data = [], height = 230 }) {
  const palette = { PASS: '#22C55E', MANUAL_REVIEW: '#F59E0B', REJECT: '#EF4444' }
  const rows = data.map((row) => ({
    ...row,
    name: row.decision === 'MANUAL_REVIEW' ? 'Review' : row.decision === 'PASS' ? 'Pass' : 'Reject',
  }))
  if (!rows.length) return <EmptyState icon="review" title="No decisions recorded" message="Decision distribution appears after the first inspection." />
  const total = rows.reduce((sum, row) => sum + row.n, 0)
  return (
    <div style={{ height }} className="chart-box donut-wrap">
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie data={rows} dataKey="n" nameKey="name" innerRadius="58%" outerRadius="82%" paddingAngle={3} stroke="none">
            {rows.map((row) => <Cell key={row.decision} fill={palette[row.decision] || '#512'} />)}
          </Pie>
          <Tooltip content={<TooltipStyle />} />
          <Legend iconType="circle" wrapperStyle={{ fontSize: 11, color: MUTED }} />
        </PieChart>
      </ResponsiveContainer>
      <div className="donut-center"><strong>{total}</strong><span>Inspection<br />decisions</span></div>
    </div>
  )
}

export function TimelineChart({ data = [], height = 250 }) {
  if (!data.length) return <EmptyState icon="clock" title="No inspection timeline yet" message="Timeline data is derived from stored inspection records." />
  return (
    <div style={{ height }} className="chart-box">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
          <defs>
            <linearGradient id="inspectionFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#5145E5" stopOpacity={0.48} />
              <stop offset="100%" stopColor="#5145E5" stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid stroke={GRID} strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="day" tick={{ fill: MUTED, fontSize: 10 }} tickLine={false} axisLine={{ stroke: GRID }} />
          <YAxis tick={{ fill: MUTED, fontSize: 10 }} tickLine={false} axisLine={false} allowDecimals={false} />
          <Tooltip content={<TooltipStyle />} />
          <Area type="monotone" dataKey="n" name="Inspections" stroke="#8B7FFF" strokeWidth={2} fill="url(#inspectionFill)" />
          <Area type="monotone" dataKey="rejects" name="Rejects" stroke="#EF4444" strokeWidth={1.5} fill="transparent" />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  )
}

export function ComparisonBars({ models = [], height = 260 }) {
  const rows = models.map((model) => ({
    name: model.name.replace('YOLO11 ', ''),
    Precision: model.metrics?.precision ?? 0,
    Recall: model.metrics?.recall ?? 0,
    'F1 score': model.metrics?.f1 ?? 0,
  }))
  return (
    <div style={{ height }} className="chart-box">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} margin={{ top: 6, right: 6, left: -18, bottom: 0 }}>
          <CartesianGrid stroke={GRID} strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="name" tick={{ fill: MUTED, fontSize: 11 }} tickLine={false} axisLine={{ stroke: GRID }} />
          <YAxis tick={{ fill: MUTED, fontSize: 11 }} tickLine={false} axisLine={false} domain={[0, 1]} />
          <Tooltip content={<TooltipStyle />} cursor={{ fill: 'rgba(81,69,229,.08)' }} />
          <Legend iconType="circle" wrapperStyle={{ fontSize: 11 }} />
          <Bar dataKey="Precision" fill="#5145E5" radius={[1, 1, 2, 2]} maxBarSize={34} />
          <Bar dataKey="Recall" fill="#22C55E" radius={[1, 1, 2, 2]} maxBarSize={34} />
          <Bar dataKey="F1 score" fill="#F59E0B" radius={[1, 1, 2, 2]} maxBarSize={34} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
