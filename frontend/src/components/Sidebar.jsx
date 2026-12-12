import Icon from './Icon'
import mark from '../assets/inspectiq-mark.svg'

export const NAV_GROUPS = [
  {
    label: 'Overview',
    items: [{ id: 'dashboard', label: 'Dashboard', icon: 'dashboard' }],
  },
  {
    label: 'Inspection',
    items: [
      { id: 'live-inspection', label: 'Live Inspection', icon: 'live' },
      { id: 'image-inspection', label: 'Image Inspection', icon: 'image' },
      { id: 'video-inspection', label: 'Video Inspection', icon: 'video' },
      { id: 'camera-inspection', label: 'Camera Inspection', icon: 'camera', badge: 'Soon' },
    ],
  },
  {
    label: 'Manufacturing',
    items: [
      { id: 'industries', label: 'Industries', icon: 'factory' },
      { id: 'products', label: 'Products', icon: 'product' },
      { id: 'production-batches', label: 'Production Batches', icon: 'batch' },
      { id: 'inspection-profiles', label: 'Inspection Profiles', icon: 'profile' },
    ],
  },
  {
    label: 'Quality Management',
    items: [
      { id: 'history', label: 'Inspection History', icon: 'history' },
      { id: 'defect-analytics', label: 'Defect Analytics', icon: 'analytics' },
      { id: 'human-review', label: 'Human Review', icon: 'review' },
      { id: 'reports', label: 'Reports', icon: 'report' },
    ],
  },
  {
    label: 'AI Management',
    items: [
      { id: 'model-registry', label: 'Model Registry', icon: 'model' },
      { id: 'model-performance', label: 'Model Performance', icon: 'performance' },
    ],
  },
  {
    label: 'Administration',
    items: [
      { id: 'organization', label: 'Organization', icon: 'building' },
      { id: 'users', label: 'Users & Roles', icon: 'users' },
      { id: 'settings', label: 'Settings', icon: 'settings' },
    ],
  },
]

export default function Sidebar({ route, navigate, collapsed, onToggle, mobileOpen, onClose }) {
  function go(id) {
    navigate(id)
    onClose()
  }

  return (
    <>
      {mobileOpen && <button className="sidebar-scrim" aria-label="Close navigation" onClick={onClose} />}
      <aside className={`sidebar ${collapsed ? 'collapsed' : ''} ${mobileOpen ? 'mobile-open' : ''}`}>
        <div className="sidebar-brand">
          <img src={mark} alt="" className="sidebar-logo" />
          {!collapsed && (
            <div className="sidebar-wordmark">
              <strong>INSPECTIQ</strong>
              <span>Visual Quality AI</span>
            </div>
          )}
          <button className="sidebar-toggle" onClick={onToggle} aria-label="Collapse sidebar">
            <Icon name={collapsed ? 'menu' : 'chevronLeft'} size={16} />
          </button>
        </div>

        <nav className="sidebar-nav">
          {NAV_GROUPS.map((group) => (
            <div className="nav-group" key={group.label}>
              {!collapsed && <div className="nav-label">{group.label}</div>}
              {group.items.map((item) => (
                <button
                  type="button"
                  key={item.id}
                  className={`nav-item ${route === item.id || (route.startsWith('inspection/') && item.id === 'history') ? 'active' : ''}`}
                  onClick={() => go(item.id)}
                  title={collapsed ? item.label : undefined}
                >
                  <Icon name={item.icon} size={18} />
                  {!collapsed && <span>{item.label}</span>}
                  {!collapsed && item.badge && <em className="nav-badge">{item.badge}</em>}
                  {!collapsed && (route === item.id || (route.startsWith('inspection/') && item.id === 'history')) && <i className="nav-active-dot" />}
                </button>
              ))}
            </div>
          ))}
        </nav>

        <div className="sidebar-foot">
          <div className="plant-card">
            <span className="plant-icon"><Icon name="factory" size={16} /></span>
            {!collapsed && (
              <div>
                <strong>Plant 04 · Steel</strong>
                <span>NEU-DET inspection cell</span>
              </div>
            )}
            <i className="online-dot" />
          </div>
          {!collapsed && <div className="sidebar-version">InspectIQ v1.0.0 · ONNX CPU</div>}
        </div>
      </aside>
    </>
  )
}
