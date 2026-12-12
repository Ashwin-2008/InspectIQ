import Icon from '../components/Icon'
import { Card, PageHeader } from '../components/ui'

const BLUEPRINTS = {
  industries: {
    title: 'Industries',
    subtitle: 'Multi-industry quality profiles are part of the InspectIQ product direction.',
    summary: 'Only the steel surface (NEU-DET) inspection profile is backed by a trained model in this build. Fabric, PCB, casting and packaging profiles have no validated model and are therefore not selectable.',
    items: [
      { name: 'Steel surfaces', state: 'Ready', detail: 'NEU-DET · 6 defect classes · YOLO11 Nano / Small / Medium' },
      { name: 'Fabric & textile', state: 'Not available', detail: 'No trained checkpoint in this workspace' },
      { name: 'PCB & electronics', state: 'Not available', detail: 'No trained checkpoint in this workspace' },
      { name: 'Casting & machining', state: 'Not available', detail: 'No trained checkpoint in this workspace' },
    ],
    requirements: ['Validated dataset license', 'Trained checkpoint with evaluation evidence', 'Class-severity policy', 'Acceptance test on customer samples'],
  },
  products: {
    title: 'Products',
    subtitle: 'Product master data is stored per inspection in free-text fields.',
    summary: 'There is no product catalogue API yet. Every inspection accepts an optional product label, which is persisted and filterable in inspection history.',
    items: [
      { name: 'Product label on inspection', state: 'Ready', detail: 'Stored as free text with each record' },
      { name: 'Product catalogue', state: 'Coming soon', detail: 'Requires master-data schema and ownership' },
      { name: 'Per-product thresholds', state: 'Coming soon', detail: 'Thresholds are currently per model' },
    ],
    requirements: ['Product master data source', 'Product to profile mapping', 'Per-product acceptance limits'],
  },
  'production-batches': {
    title: 'Production Batches',
    subtitle: 'Batch traceability is captured as a free-text reference per inspection.',
    summary: 'Batch references are stored and filterable. Batch lifecycle, genealogy and aggregation are not implemented.',
    items: [
      { name: 'Batch reference on inspection', state: 'Ready', detail: 'Stored and filterable in history' },
      { name: 'Batch lifecycle', state: 'Coming soon', detail: 'Requires ERP / MES integration' },
      { name: 'Batch yield report', state: 'Coming soon', detail: 'Requires agreed yield definition' },
    ],
    requirements: ['MES / ERP integration contract', 'Batch state machine', 'Retention policy'],
  },
  'inspection-profiles': {
    title: 'Inspection Profiles',
    subtitle: 'Inspection profiles define the class policy applied to a line.',
    summary: 'A single provisional policy is loaded from backend/config/decision_rules.yaml and versioned in every record. Profile authoring in the UI is not implemented.',
    items: [
      { name: 'Provisional steel policy', state: 'Ready', detail: 'decision_rules v1 · versioned per inspection' },
      { name: 'Profile editor', state: 'Coming soon', detail: 'Policy must currently be edited in the YAML file' },
      { name: 'Profile approval workflow', state: 'Coming soon', detail: 'Requires user roles' },
    ],
    requirements: ['Editable policy store', 'Approval workflow', 'Role-based permissions'],
  },
  organization: {
    title: 'Organization',
    subtitle: 'Tenant, plant and line management is not implemented.',
    summary: 'InspectIQ currently runs as a single local deployment. Plant and line labels shown in the UI are static context, not managed entities.',
    items: [
      { name: 'Single-plant deployment', state: 'Ready', detail: 'Local FastAPI service, SQLite storage' },
      { name: 'Multi-plant management', state: 'Coming soon', detail: 'Requires tenant model and authentication' },
      { name: 'Line configuration', state: 'Coming soon', detail: 'Static label only' },
    ],
    requirements: ['Authentication and session management', 'Tenant data model', 'Audit log'],
  },
  users: {
    title: 'Users & Roles',
    subtitle: 'No authentication is implemented in this build.',
    summary: 'Reviewer names are stored as text. Access control, SSO and role separation are not implemented, so this page does not pretend to manage users.',
    items: [
      { name: 'Reviewer attribution', state: 'Ready', detail: 'Reviewer name stored with each review' },
      { name: 'Authentication', state: 'Not available', detail: 'Service is intended for a trusted local network' },
      { name: 'Roles & permissions', state: 'Coming soon', detail: 'Requires identity provider decision' },
    ],
    requirements: ['Identity provider', 'Role matrix', 'Session and token handling', 'Audit trail'],
  },
}

export default function Blueprint({ page, navigate }) {
  const spec = BLUEPRINTS[page] || BLUEPRINTS.industries
  return (
    <div className="page">
      <PageHeader
        title={spec.title}
        subtitle={spec.subtitle}
        actions={<span className="capability-pill unavailable"><i /> Partially available</span>}
      />

      <div className="blueprint-layout">
        <Card className="blueprint-hero">
          <span className="eyebrow">HONEST STATUS</span>
          <h2>What works today, and what does not</h2>
          <p>{spec.summary}</p>
          <div className="blueprint-actions">
            <button className="btn primary" onClick={() => navigate('image-inspection')}><Icon name="scan" size={16} /> Inspect an image</button>
            <button className="btn secondary" onClick={() => navigate('history')}><Icon name="history" size={16} /> Inspection history</button>
          </div>
        </Card>

        <Card title="Readiness" subtitle="Implemented surface vs. planned scope" flush>
          <div className="readiness-list">
            {spec.items.map((item) => (
              <div key={item.name} className="readiness-row">
                <span className={`state-chip ${item.state === 'Ready' ? 'ready' : item.state === 'Not available' ? 'blocked' : 'soon'}`}>{item.state}</span>
                <div><strong>{item.name}</strong><small>{item.detail}</small></div>
              </div>
            ))}
          </div>
        </Card>
      </div>

      <Card title="To enable this module" subtitle="Documented requirements — nothing here is stubbed with fake data">
        <ul className="requirements-list">
          {spec.requirements.map((requirement) => <li key={requirement}>{requirement}</li>)}
        </ul>
      </Card>
    </div>
  )
}
