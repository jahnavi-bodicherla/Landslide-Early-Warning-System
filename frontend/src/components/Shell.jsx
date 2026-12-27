import { useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import {
  Activity, Bell, Bot, BrainCircuit, Clapperboard, FlaskConical, Gauge, Info, Map, Megaphone, Menu,
  Radio, ShieldAlert, Siren, Truck, UserCircle, X, BellRing,
} from 'lucide-react'
import { usePlatform } from '../lib/platform'
import { api } from '../lib/api'
import { ago } from '../lib/format'

const NAV = [
  { group: 'Operations', items: [
    { to: '/command-centre', label: 'Command centre', icon: Gauge },
    { to: '/risk-intelligence', label: 'Risk intelligence', icon: Map },
    { to: '/monitoring', label: 'Monitoring', icon: Radio },
    { to: '/incidents', label: 'Incident command', icon: Siren },
    { to: '/alerts', label: 'Alerts', icon: ShieldAlert },
    { to: '/public-warnings', label: 'Public warnings', icon: Megaphone },
    { to: '/response-operations', label: 'Response operations', icon: Truck },
  ] },
  { group: 'Analysis', items: [
    { to: '/scenario-lab', label: 'Scenario lab', icon: FlaskConical },
    { to: '/regional-intelligence', label: 'Regional intelligence', icon: Activity },
    { to: '/ai-intelligence', label: 'AI / model intelligence', icon: BrainCircuit },
    { to: '/data-health', label: 'Data health', icon: Bot },
  ] },
  { group: 'Presentation', items: [
    { to: '/demo', label: 'Demo mode', icon: Clapperboard },
    { to: '/about', label: 'About the prototype', icon: Info },
  ] },
]

function Clock() {
  const [now, setNow] = useState(new Date())
  useEffect(() => { const t = setInterval(() => setNow(new Date()), 1000); return () => clearInterval(t) }, [])
  return (
    <span className="num text-[15px] font-semibold" aria-label="Current time, India Standard Time">
      {now.toLocaleTimeString('en-GB', { timeZone: 'Asia/Kolkata', hour12: false })}
      <span className="ml-1 text-[11px] font-medium text-mute">IST</span>
    </span>
  )
}

const KINDS = ['ALL', 'EMERGENCY', 'WARNING', 'PUBLIC_ALERT', 'SOS', 'EMERGENCY_REPORT', 'RESPONSE', 'COMMUNICATION', 'DATA_QUALITY', 'SYSTEM']

function Notifications({ open, onClose }) {
  const { notifications, refresh } = usePlatform()
  const [kind, setKind] = useState('ALL')
  const nav = useNavigate()
  if (!open) return null
  const rows = notifications.notifications.filter((n) => kind === 'ALL' || n.type === kind)
  return (
    <div className="fixed inset-0 z-[2000]" role="dialog" aria-modal="true" aria-label="Notification centre">
      <button className="absolute inset-0 bg-black/40" aria-label="Close notifications" onClick={onClose} />
      <aside className="absolute right-0 top-0 flex h-full w-full max-w-md flex-col border-l border-rule bg-deck">
        <header className="flex items-center justify-between border-b border-rule px-4 py-3">
          <h2 className="font-cond text-lg font-bold">Notifications</h2>
          <div className="flex gap-2">
            <button className="btn" onClick={async () => { await api.post('/api/notifications/read'); refresh() }}>Mark all read</button>
            <button className="btn" onClick={onClose} aria-label="Close"><X className="h-4 w-4" /></button>
          </div>
        </header>
        <div className="flex flex-wrap gap-1 border-b border-rule px-4 py-2">
          {KINDS.map((k) => (
            <button key={k} onClick={() => setKind(k)} className={`tag ${kind === k ? 'border-rain text-rain' : ''}`}>
              {k === 'ALL' ? 'All' : k.replace('_', ' ').toLowerCase()}
            </button>
          ))}
        </div>
        <ul className="flex-1 overflow-y-auto">
          {rows.length === 0 && <li className="p-4 text-soft">No notifications of this type.</li>}
          {rows.map((n) => (
            <li key={n.id} className={`border-b border-rule ${n.read ? '' : 'bg-raise/60'}`}>
              <button className="flex w-full gap-3 px-4 py-2.5 text-left hover:bg-raise"
                onClick={() => { if (n.incident_id) nav('/incidents'); else if (n.zone_id) nav(`/location/${n.zone_id}`); onClose() }}>
                <span className="w-5 shrink-0 text-center" aria-hidden="true">{n.icon}</span>
                <span className="min-w-0 flex-1">
                  <span className="block text-[13px] font-medium">{n.title}</span>
                  {n.detail && <span className="block truncate text-xs text-soft">{n.detail}</span>}
                </span>
                <span className="num shrink-0 text-[11px] text-mute">{ago(n.at)}</span>
              </button>
            </li>
          ))}
        </ul>
      </aside>
    </div>
  )
}

function Nav({ collapsed, onNavigate }) {
  return (
    <nav aria-label="Command navigation" className="flex h-full flex-col">
      <div className={`border-b border-rule ${collapsed ? 'px-2 py-3' : 'px-4 py-3.5'}`}>
        {collapsed ? (
          <div className="font-cond text-lg font-bold text-rain" title="Adaptive Landslide Intelligence & Early Response System">ALI</div>
        ) : (
          <>
            <div className="font-cond text-[15px] font-bold leading-tight">Adaptive Landslide Intelligence<br />&amp; Early Response System</div>
            <div className="mt-1 text-[11px] text-mute">Powered by Idea2Forge</div>
          </>
        )}
      </div>
      <div className="flex-1 overflow-y-auto py-2">
        {NAV.map((g) => (
          <div key={g.group} className="mb-2">
            {!collapsed && <div className="px-4 pb-1 pt-2 text-[11px] text-mute">{g.group}</div>}
            {g.items.map(({ to, label, icon: Icon }) => (
              <NavLink key={to} to={to} onClick={onNavigate} title={collapsed ? label : undefined}
                className={({ isActive }) => `flex items-center gap-2.5 border-l-2 py-1.5 text-[13px] ${collapsed ? 'justify-center px-2' : 'px-4'} ${isActive ? 'border-rain bg-raise text-ink' : 'border-transparent text-soft hover:bg-raise/60 hover:text-ink'}`}>
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                {!collapsed && <span className="truncate">{label}</span>}
              </NavLink>
            ))}
          </div>
        ))}
      </div>
      {!collapsed && (
        <div className="border-t border-rule px-4 py-3 text-[11px] leading-snug text-mute">
          Prototype. Sensors, warnings and all communication are simulated. Not an official warning system.
        </div>
      )}
    </nav>
  )
}

export default function Shell() {
  const { summary, notifications, error, syncing } = usePlatform()
  const [drawer, setDrawer] = useState(false)
  const [mobileNav, setMobileNav] = useState(false)
  const [collapsed, setCollapsed] = useState(false)
  const loc = useLocation()
  const nav = useNavigate()
  useEffect(() => setMobileNav(false), [loc.pathname])

  const emergencies = summary?.emergencies || 0
  const health = summary?.system_health

  return (
    <div className="flex h-full">
      <aside className={`hidden shrink-0 border-r border-rule bg-deck md:block ${collapsed ? 'w-14' : 'w-60'}`}>
        <Nav collapsed={collapsed} />
      </aside>
      {mobileNav && (
        <div className="fixed inset-0 z-[1900] md:hidden">
          <button className="absolute inset-0 bg-black/50" aria-label="Close menu" onClick={() => setMobileNav(false)} />
          <aside className="absolute left-0 top-0 h-full w-64 border-r border-rule bg-deck"><Nav onNavigate={() => setMobileNav(false)} /></aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-12 shrink-0 items-center gap-3 border-b border-rule bg-deck px-3">
          <button className="btn px-2 md:hidden" onClick={() => setMobileNav(true)} aria-label="Open menu"><Menu className="h-4 w-4" /></button>
          <button className="btn hidden px-2 md:inline-flex" onClick={() => setCollapsed(!collapsed)} aria-label={collapsed ? 'Expand navigation' : 'Collapse navigation'}><Menu className="h-4 w-4" /></button>

          <button onClick={() => nav('/incidents')}
            className={`flex items-center gap-2 rounded-sm px-2.5 py-1 font-cond text-[13px] font-bold ${emergencies ? 'beat bg-emergency text-white' : 'border border-rule2 text-soft'}`}
            aria-label={emergencies ? `${emergencies} zones in emergency` : 'No active emergency'}>
            <Siren className="h-4 w-4" aria-hidden="true" />
            {emergencies ? `${emergencies} EMERGENCY` : 'No active emergency'}
          </button>

          <div className="hidden items-center gap-4 lg:flex">
            <span className="text-[13px] text-soft">Zones <b className="num text-ink">{summary?.zones ?? '—'}</b></span>
            <span className="text-[13px] text-soft">Live streams <b className="num text-ink">{summary?.active_sensor_streams ?? '—'}</b></span>
            <button onClick={() => nav('/data-health')} className="text-[13px] text-soft hover:text-ink" title={summary?.system_health_basis}>
              System health <b className={`num ${health >= 95 ? 'text-stable' : health >= 85 ? 'text-watch' : 'text-evacuate'}`}>{health ?? '—'}%</b>
            </button>
          </div>

          <div className="ml-auto flex items-center gap-3">
            {syncing && <span className="hidden text-xs text-rain sm:inline" role="status">Synchronizing…</span>}
            {error && <span className="hidden text-xs text-evacuate sm:inline" role="alert">Backend offline</span>}
            <span className="tag hidden border-watch/50 text-watch sm:inline-flex">Prototype</span>
            <Clock />
            <button className="btn relative px-2" onClick={() => setDrawer(true)} aria-label={`Notifications, ${notifications.unread} unread`}>
              {notifications.unread ? <BellRing className="h-4 w-4" /> : <Bell className="h-4 w-4" />}
              {notifications.unread > 0 && <span className="num absolute -right-1.5 -top-1.5 rounded-sm bg-emergency px-1 text-[10px] font-bold text-white">{notifications.unread}</span>}
            </button>
            <details className="relative">
              <summary className="btn list-none px-2" aria-label="Operator menu"><UserCircle className="h-4 w-4" /></summary>
              <div className="absolute right-0 z-[1500] mt-1 w-56 border border-rule bg-deck p-3 text-[13px]">
                <div className="font-medium">Demo operator</div>
                <div className="hint">Prototype session — no sign-in</div>
                <hr className="my-2 border-rule" />
                <button className="block w-full py-1 text-left text-soft hover:text-ink" onClick={() => nav('/data-health')}>System health</button>
                <button className="block w-full py-1 text-left text-soft hover:text-ink" onClick={() => nav('/about')}>About this prototype</button>
                <a className="block py-1 text-soft hover:text-ink" href={`${api.base}/docs`} target="_blank" rel="noreferrer">API documentation</a>
              </div>
            </details>
          </div>
        </header>

        {syncing && !error && (
          <div className="border-b border-rain/40 bg-rain/10 px-4 py-2 text-[13px]" role="status">
            Synchronizing demo… the backend is rebuilding its state. This takes a few seconds.
          </div>
        )}
        {error && (
          <div className="border-b border-evacuate/50 bg-evacuate/10 px-4 py-2 text-[13px]" role="alert">{error}</div>
        )}
        <main className="min-h-0 flex-1 overflow-y-auto">
          <Outlet />
        </main>
      </div>
      <Notifications open={drawer} onClose={() => setDrawer(false)} />
    </div>
  )
}
