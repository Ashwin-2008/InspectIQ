import Icon from '../components/Icon'
import { Card, PageHeader } from '../components/ui'

export default function SourceUnavailable({ mode = 'camera', capabilities, navigate }) {
  const isLive = mode === 'live'
  return (
    <div className="page">
      <PageHeader
        title={isLive ? 'Live Inspection' : 'Camera Inspection'}
        subtitle={isLive ? 'Continuous line monitoring requires an integrated frame source.' : 'Local USB and industrial camera capture is not enabled in this build.'}
        actions={<span className="capability-pill unavailable"><i /> Coming soon</span>}
      />

      <div className="unavailable-layout">
        <Card className="unavailable-hero">
          <div className="signal-visual">
            <i className="ring r1" /><i className="ring r2" /><i className="ring r3" />
            <span><Icon name={isLive ? 'live' : 'camera'} size={35} /></span>
          </div>
          <span className="eyebrow">INTEGRATION NOT ACTIVE</span>
          <h2>{isLive ? 'No live source is connected' : 'Local camera capture is coming soon'}</h2>
          <p>
            {isLive
              ? 'The inference pipeline is available for uploaded images and sampled video. This screen will remain unavailable until a validated camera or RTSP source is integrated and tested end-to-end.'
              : 'This page is deliberately marked unavailable. Browser camera permissions, device lifecycle and frame transport have not been implemented and tested against the inspection backend.'}
          </p>
          <div className="unavailable-actions">
            <button className="btn primary" onClick={() => navigate('image-inspection')}><Icon name="image" size={16} /> Inspect an image</button>
            <button className="btn secondary" onClick={() => navigate('video-inspection')}><Icon name="video" size={16} /> Inspect a video</button>
          </div>
        </Card>

        <div className="unavailable-side">
          <Card title="Source readiness" subtitle="Runtime capability contract">
            <div className="capability-list">
              <div><span><Icon name="check" size={15} /> Image upload</span><b className="ok">Available</b></div>
              <div><span><Icon name="check" size={15} /> Sampled video</span><b className="ok">Available</b></div>
              <div><span><Icon name="x" size={15} /> Local camera</span><b>{capabilities?.camera ? 'Available' : 'Unavailable'}</b></div>
              <div><span><Icon name="x" size={15} /> RTSP / CCTV</span><b>{capabilities?.rtsp ? 'Available' : 'Unavailable'}</b></div>
            </div>
          </Card>
          <Card title="Integration requirements" subtitle="Not started">
            <ul className="requirements-list">
              <li>Device discovery and camera permission flow</li>
              <li>Validated frame transport into the shared preprocessing contract</li>
              <li>Stream lifecycle, reconnect and operator controls</li>
              <li>Frame-level storage policy and retention limits</li>
              <li>End-to-end acceptance test on the Plant 04 inspection cell</li>
            </ul>
          </Card>
        </div>
      </div>
    </div>
  )
}
