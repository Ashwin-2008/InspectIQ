import { useState } from 'react'
import Icon from '../components/Icon'
import InspectionStudio from '../components/InspectionStudio'
import { PageHeader } from '../components/ui'

export default function ImageInspection({ models, activeId, refreshSummary, navigate }) {
  const [modelId, setModelId] = useState(activeId)
  const [last, setLast] = useState(null)

  return (
    <div className="page">
      <PageHeader
        title="Image Inspection"
        subtitle="Inspect a still surface frame with the active YOLO11 model. Every run is stored with its model version and confidence gate."
        actions={
          <button type="button" className="btn secondary" onClick={() => navigate('history')}>
            <Icon name="history" size={16} /> Inspection history
          </button>
        }
      />
      <InspectionStudio
        models={models}
        activeId={activeId}
        onModelChange={setModelId}
        onComplete={(inspection) => {
          setLast(inspection)
          refreshSummary()
        }}
      />
      {last && (
        <div className="alert success">
          <Icon name="check" size={16} />
          Inspection <b>{last.id}</b> saved with decision <b>{last.decision.replace('_', ' ')}</b>. Model {last.model_name} v{last.model_version}.
          <button type="button" className="btn ghost small" onClick={() => navigate(`inspection/${last.id}`)}>Open full record</button>
        </div>
      )}
    </div>
  )
}
