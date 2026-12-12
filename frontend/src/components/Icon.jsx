const ICONS = {
  dashboard: 'M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z',
  live: 'M4 7V5a1 1 0 0 1 1-1h3M16 4h3a1 1 0 0 1 1 1v3M20 16v3a1 1 0 0 1-1 1h-3M8 20H5a1 1 0 0 1-1-1v-3M8 12h8M12 8v8',
  image: 'M4 5h16v14H4zM8 15l2.5-4 2 3 2-2.5 2.5 5.5',
  video: 'M4 6h12v12H4zM16 9l4-2v10l-4-2',
  camera: 'M4 8h4l1.5-3h5l1.5 3h4v10H4zM9 13h6',
  factory: 'M3 21V9l6 3V8l6-3v10h6V21zM7 17h2M13 17h2',
  product: 'M4 7l8-4 8 4v10l-8 4-8-4zM4 7l8 4 8-4M12 11v10',
  batch: 'M5 5h8v8H5zM11 11h8v8h-8zM8 9h2M14 15h2',
  profile: 'M5 4h14v16H5zM8 8h8M8 12h8M8 16h5',
  history: 'M4 5h16v15H4zM8 9h8M8 13h5M8 17h3',
  analytics: 'M4 20V4M4 20h16M8 16v-5M12 16V7M16 16v-8',
  review: 'M4 5h10l3 3-3 3H4zM4 15h12l3 3-3 3H4zM17 8l3 3-3 3',
  report: 'M6 3h9l3 3v15H6zM9 8h6M9 12h6M9 16h4',
  model: 'M4 6h16v5H4zM4 14h16v5H4zM7 8h1M7 16h1M15 8h1M15 16h1',
  performance: 'M4 19h16M6 16l3-5 3 2 4-7 3 3',
  building: 'M4 21V5h7v7h3v7h6v2M7 9h1M7 13h1M7 17h1M11 13h1M11 17h1',
  users: 'M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM3 21c0-4 2.5-6 6-6s6 2 6 6M17 8a3 3 0 1 0 0 6M17 14c2.5 0 4 2 4 5',
  settings: 'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 2v3M12 19v3M2 12h3M19 12h3M4.5 4.5l2 2M17.5 17.5l2 2M19.5 4.5l-2 2M6.5 17.5l-2 2',
  chevron: 'M8 10l4 4 4-4',
  chevronLeft: 'M14 6l-6 6 6 6',
  menu: 'M4 7h16M4 12h16M4 17h16',
  bell: 'M18 16H6a3 3 0 0 1-2-3V9a6 6 0 0 1 12 0v4a3 3 0 0 1-2 3zM9 19a3 3 0 0 1 6 0',
  search: 'M10.5 17a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13zM15 15l5 5',
  plus: 'M12 5v14M5 12h14',
  upload: 'M12 16V4m0 0L7 9m5-5 5 5M5 20h14',
  download: 'M12 4v12m0 0 5-5m-5 5-5-5M5 20h14',
  refresh: 'M20 8a8 8 0 1 0-1.5 8M20 4v4h-4M4 20v-4h4',
  check: 'M1 6l3 3 5-6',
  alert: 'M12 8v5M12 16h.01M10.3 3.6 1.8 18a2 2 0 0 1 1.7 3h17a2 2 0 0 1 1.7-3L13.7 3.6a2 2 0 0 0-3.4 0z',
  x: 'M6 6l12 12M18 6L6 18',
  clock: 'M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16zM12 8v4l3 2',
  shield: 'M12 3 4 6v5c0 5 3.4 8.6 8 10 4.6-1.4 8-5 8-10V6l-8-3zM9 12l2 2 4-4',
  arrow: 'M5 12h14m-5-5 5 5-5 5',
  play: 'M8 5l11 7-11 7z',
  filter: 'M4 5h16M7 12h10M9 19h6',
  grid: 'M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z',
  scan: 'M4 8V5a1 1 0 0 1 1-1h3M16 4h3a1 1 0 0 1 1 1v3M20 16v3a1 1 0 0 1-1 1h-3M8 20H5a1 1 0 0 1-1-1v-3M9 12h6M12 9v6',
  database: 'M4 5h16v14H4zM4 11h16M8 8h8M8 15h8',
  rows: 'M4 5h16v3H4zM4 10h16v3H4zM4 15h16v3H4z',
  note: 'M5 3h11l3 3v15H5zM8 9h8M8 13h8M8 17h5',
  timer: 'M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16zM12 7v5h4',
  info: 'M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16zM12 10v1M12 14v3',
}

export default function Icon({ name, size = 18, className = '' }) {
  const path = ICONS[name] || ICONS.grid
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.55"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={`icon ${className}`}
      aria-hidden="true"
    >
      <path d={path} />
    </svg>
  )
}
