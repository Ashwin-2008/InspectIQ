import { useRef, useState } from 'react'
import { inspectVideo } from '../api'
import Icon from '../components/Icon'
import { Card, EmptyState, PageHeader, Spinner, StatusBadge, formatDate, ms } from '../components/ui'

export default function VideoInspection({ models, activeId, refreshSummary, navigate }) {
  const [file, setFile] = useState(null)
  const [url, setUrl] = useState(null)
  const [modelId, setModelId] = useState(activeId || '')
  const [sampleFps, setSampleFps] = useState(1)
  const [maxFrames, setMaxFrames] = useState(36)
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const inputRef = useRef(null)

  function choose(next) {
    if (!next) return
    if (!next.type.startsWith('video/')) {
      setError('Choose an MP4, AVI, MOV or MKV video.')
      return
    }
    if (next.size > 60 * 1024 * 1024) {
      setError('Video exceeds the 60 MB inspection limit.')
      return
    }
    setFile(next)
    setUrl(URL.createObjectURL(next))
    setResult(null)
    setError('')
  }

  async function run() {
    setBusy(true)
    setError('')
    try {
      const inspection = await inspectVideo(file, { modelId, sampleFps, maxFrames })
      setResult(inspection)
      refreshSummary()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const summary = result?.video_summary
  const timeline = summary?.timeline || []

  return (
    <div className="page">
      <PageHeader
        title="Video Inspection"
        subtitle="Sample frames from a recorded line video, run the shared inference pipeline, and aggregate a frame-level defect timeline."
        actions={<span className="capability-pill available"><i /> Backend available</span>}
      />

      <div className="studio-grid video-grid">
        <Card title="Video source" subtitle="Frames are sampled — every frame is intentionally not processed">
          <div className="field-grid">
            <div className="field">
              <label htmlFor="video-model">Inspection model</label>
              <select id="video-model" value={modelId} onChange={(event) => setModelId(event.target.value)}>
                {models.map((model) => <option key={model.id} value={model.id}>{model.name} · v{model.version}</option>)}
              </select>
            </div>
            <div className="field">
              <label htmlFor="video-fps">Sample rate (frames / second)</label>
              <input id="video-fps" type="number" min="0.1" max="10" step="0.1" value={sampleFps} onChange={(event) => setSampleFps(Number(event.target.value))} />
            </div>
            <div className="field">
              <label htmlFor="video-frames">Maximum sampled frames</label>
              <input id="video-frames" type="number" min="1" max="120" value={maxFrames} onChange={(event) => setMaxFrames(Number(event.target.value))} />
            </div>
          </div>

          <div className="upload-zone video-drop" onClick={() => inputRef.current?.click()}>
            <input ref={inputRef} hidden type="file" accept="video/mp4,video/x-msvideo,video/quicktime,video/x-matroska" onChange={(event) => choose(event.target.files?.[0])} />
            {url ? (
              <video src={url} controls muted />
            ) : (
              <><span className="upload-icon"><Icon name="video" size={24} /></span><strong>Drop a recorded inspection video</strong><span>MP4 · AVI · MOV · MKV · max 60 MB</span></>
            )}
          </div>
          {file && <div className="inline-meta"><span>{file.name}</span><span>{(file.size / 1048576).toFixed(1)} MB</span></div>}

          <div className="studio-actions">
            <button type="button" className="btn primary" disabled={busy || !file || !modelId} onClick={run}>
              {busy ? <Spinner label="Sampling & inspecting" /> : <><Icon name="play" size={16} /> Process video</>}
            </button>
          </div>
          {error && <div className="alert error"><Icon name="alert" size={16} /> {error}</div>}
          <p className="form-note">Sampling and frame caps are enforced by the backend. Processing is synchronous and limited to the configured cap.</p>
        </Card>

        <Card title="Video inspection summary" subtitle="Aggregate decision and sampled-frame evidence">
          {!result ? (
            <EmptyState icon="video" title="No video inspection yet" message="A sampled-frame summary and timeline will appear here after processing." />
          ) : (
            <>
              <div className="result-summary">
                <div className="result-metric"><span>Decision</span><strong className={`decision-text ${result.decision.toLowerCase()}`}>{result.decision.replace('_', ' ')}</strong></div>
                <div className="result-metric"><span>Sampled frames</span><strong>{summary?.sampled_frames}</strong></div>
                <div className="result-metric"><span>Source duration</span><strong>{summary?.duration_s}s</strong></div>
                <div className="result-metric"><span>Reject frames</span><strong>{summary?.reject_frames}</strong></div>
                <div className="result-metric"><span>Review frames</span><strong>{summary?.review_frames}</strong></div>
                <div className="result-metric"><span>Inference avg</span><strong>{ms(result.inference_ms)}</strong></div>
              </div>
              {result.annotated_url && <img className="video-preview" src={result.annotated_url} alt="First annotated sampled frame" />}
              <div className="viewer-footer">
                <span className="mono">{result.id}</span>
                <span>{formatDate(result.created_at)}</span>
                <button type="button" className="btn ghost small" onClick={() => navigate(`inspection/${result.id}`)}>Open record</button>
              </div>
            </>
          )}
        </Card>
      </div>

      {timeline.length > 0 && (
        <Card title="Defect occurrence timeline" subtitle={`${timeline.length} sampled frames · 1 fps source interpretation`}>
          <div className="frame-timeline">
            {timeline.map((frame) => (
              <button type="button" key={frame.frame} className={`frame-tick ${frame.decision.toLowerCase()}`} title={`${frame.timestamp_s}s · ${frame.decision}`} onClick={() => navigate(`inspection/${result.id}`)}>
                <span style={{ height: `${Math.max(12, (frame.top_confidence || 0) * 100)}%` }} />
              </button>
            ))}
          </div>
          <div className="timeline-axis"><span>0s</span><span>{summary?.duration_s}s</span></div>
          <div className="table-wrap compact-table">
            <table>
              <thead><tr><th>Frame</th><th>Timestamp</th><th>Decision</th><th>Defects</th><th>Top confidence</th><th>Inference</th></tr></thead>
              <tbody>
                {timeline.slice(0, 20).map((frame) => (
                  <tr key={frame.frame}>
                    <td className="mono">#{frame.frame}</td>
                    <td>{frame.timestamp_s}s</td>
                    <td><StatusBadge decision={frame.decision} size="small" /></td>
                    <td>{frame.defects}</td>
                    <td>{frame.top_confidence == null ? '—' : `${(frame.top_confidence * 100).toFixed(1)}%`}</td>
                    <td>{ms(frame.inference_ms)}</td>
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
