import { useEffect, useState } from 'react'
import { getCapabilities, getModels, getSummary } from './api'
import Icon from './components/Icon'
import Sidebar from './components/Sidebar'
import { NAV_GROUPS } from './components/Sidebar'
import { Spinner } from './components/ui'
import Dashboard from './pages/Dashboard'
import ImageInspection from './pages/ImageInspection'
import VideoInspection from './pages/VideoInspection'
import SourceUnavailable from './pages/SourceUnavailable'
import History from './pages/History'
import InspectionDetail from './pages/InspectionDetail'
import DefectAnalytics from './pages/DefectAnalytics'
import HumanReview from './pages/HumanReview'
import Reports from './pages/Reports'
import ModelRegistry from './pages/ModelRegistry'
import ModelPerformance from './pages/ModelPerformance'
import Blueprint from './pages/Blueprint'
import Settings from './pages/Settings'

const TITLES = Object.fromEntries(NAV_GROUPS.flatMap((group) => group.items).map((item) => [item.id, item.label]))

const BLUEPRINT_PAGES = ['industries', 'products', 'production-batches', 'inspection-profiles', 'organization', 'users']

function parseRoute(hash) {
  const path = hash.replace(/^#\/?/, '')
  const [page, param] = path.split('/')
  return { page: page || 'dashboard', param: param || '' }
}

export default function App() {
  const [route, setRoute] = useState(parseRoute(window.location.hash))
  const [models, setModels] = useState([])
  const [activeId, setActiveId] = useState('')
  const [summary, setSummary] = useState(null)
  const [capabilities, setCapabilities] = useState(null)
  const [offline, setOffline] = useState('')
  const [ready, setReady] = useState(false)
  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)

  useEffect(() => {
    const onHash = () => { setRoute(parseRoute(window.location.hash)); setMobileOpen(false) }
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  function navigate(id) {
    if (route.page === id && id !== 'history') return
    window.location.hash = `#/${id}`
  }

  async function refreshModels() {
    try {
      const data = await getModels()
      setModels(data.models || [])
      setActiveId(data.active_model || '')
      setOffline('')
    } catch (err) {
      setOffline(err.message)
    }
  }

  async function refreshSummary() {
    try {
      setSummary(await getSummary())
    } catch (err) {
      setOffline(err.message)
    }
  }

  useEffect(() => {
    Promise.all([refreshModels(), refreshSummary(), getCapabilities().then(setCapabilities).catch(() => null)])
      .finally(() => setReady(true))
    const timer = setInterval(refreshSummary, 60000)
    return () => clearInterval(timer)
  }, [])

  const active = models.find((model) => model.id === activeId)
  const page = route.page

  let content
  if (!ready) content = <div className="app-loading"><Spinner label="Connecting to inspection service" /></div>
  else if (page === 'dashboard') content = <Dashboard models={models} activeId={activeId} navigate={navigate} summary={summary} refreshSummary={refreshSummary} capabilities={capabilities} />
  else if (page === 'live-inspection' || page === 'camera-inspection') content = <SourceUnavailable mode={page === 'live-inspection' ? 'live' : 'camera'} capabilities={capabilities} navigate={navigate} />
  else if (page === 'image-inspection') content = <ImageInspection models={models} activeId={activeId} refreshSummary={refreshSummary} navigate={navigate} />
  else if (page === 'video-inspection') content = <VideoInspection models={models} activeId={activeId} refreshSummary={refreshSummary} navigate={navigate} />
  else if (page === 'history') content = <History models={models} navigate={navigate} />
  else if (page === 'inspection') content = <InspectionDetail inspectionId={route.param} navigate={navigate} refreshSummary={refreshSummary} />
  else if (page === 'defect-analytics') content = <DefectAnalytics refreshSummary={refreshSummary} />
  else if (page === 'human-review') content = <HumanReview navigate={navigate} summary={summary} />
  else if (page === 'reports') content = <Reports navigate={navigate} />
  else if (page === 'model-registry') content = <ModelRegistry models={models} activeId={activeId} refreshModels={refreshModels} navigate={navigate} />
  else if (page === 'model-performance') content = <ModelPerformance models={models} activeId={activeId} navigate={navigate} />
  else if (page === 'settings') content = <Settings models={models} activeId={activeId} capabilities={capabilities} />
  else if (BLUEPRINT_PAGES.includes(page)) content = <Blueprint page={page} navigate={navigate} />
  else content = <Dashboard models={models} activeId={activeId} navigate={navigate} summary={summary} refreshSummary={refreshSummary} capabilities={capabilities} />

  return (
    <div className={`app-shell ${collapsed ? 'nav-collapsed' : ''}`}>
      <Sidebar
        route={page === 'inspection' ? 'inspection/' + route.param : page}
        navigate={navigate}
        collapsed={collapsed}
        onToggle={() => setCollapsed(!collapsed)}
        mobileOpen={mobileOpen}
        onClose={() => setMobileOpen(false)}
      />
      <div className="app-main">
        <header className="topbar">
          <button className="btn icon-btn mobile-menu" onClick={() => setMobileOpen(true)} aria-label="Open navigation"><Icon name="menu" size={18} /></button>
          <nav className="breadcrumb">
            <span>Plant 04</span><i>/</i><span>Steel inspection</span><i>/</i><strong>{page === 'inspection' ? 'Inspection record' : TITLES[page] || 'Dashboard'}</strong>
          </nav>
          <div className="topbar-right">
            <span className={`service-chip ${offline ? 'down' : 'up'}`}><i /> {offline ? 'API offline' : 'Inspection service online'}</span>
            <span className="topbar-divider" />
            <span className="model-chip" title={active ? `${active.name} v${active.version}` : 'No active model'}>
              <Icon name="model" size={14} /> {active ? `${active.name} · v${active.version}` : 'No model'}
            </span>
            <button className="btn icon-btn" title="Model registry" onClick={() => navigate('model-registry')}><Icon name="bell" size={17} /></button>
            <span className="avatar">QA</span>
          </div>
        </header>

        {offline && (
          <div className="alert error service-alert">
            <Icon name="alert" size={16} /> Cannot reach the inspection service: {offline}. Start the backend on port 8000 or set <code>VITE_API_BASE</code>.
            <button className="btn ghost small" onClick={() => { refreshModels(); refreshSummary() }}>Retry</button>
          </div>
        )}

        <main className="app-content">{content}</main>
        <footer className="app-footer">
          <span>InspectIQ · Industrial visual quality assurance</span>
          <span>Historical evaluation metrics are not a guarantee of production performance.</span>
        </footer>
      </div>
    </div>
  )
}
